"""Command line interface: scan -> apply (batched, verified) -> restore."""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from .adb import AdbClient, AdbError, looks_refused
from .plan import build_plan, parse_package_list
from .profiles import detect_brand, list_profiles, load_profile

BACKUP_DIR = Path("backups")


def _client(args) -> AdbClient:
    return AdbClient(args.host, adb_path=args.adb)


def _save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _print_plan(plan: dict) -> None:
    print(f"品牌配置: {plan['brand_name']} ({plan['brand']})")
    print(f"当前桌面: {plan.get('home_owner') or '未知'}（桌面不会被停用）")
    print(f"\n将停用 {len(plan['targets'])} 个包:")
    for t in plan["targets"]:
        tier = "安全" if t["tier"] == "safe" else "谨慎"
        print(f"  [{tier}] {t['package']}  {t['desc']}")
    if plan["caution_available"]:
        print(f"\n谨慎项 {len(plan['caution_available'])} 个（默认不停用，加 --include-caution 才包含）:")
        for t in plan["caution_available"]:
            print(f"  [谨慎] {t['package']}  {t['desc']}")
    if plan["skipped"]:
        print("\n已跳过（安全规则）:")
        for s in plan["skipped"]:
            print(f"  {s['package']}: {s['reason']}")
    if plan["unknown_candidates"]:
        print("\n疑似广告/统计但未收录的包（只报告，不自动停用）:")
        for pkg in plan["unknown_candidates"]:
            print(f"  {pkg}")


def cmd_scan(args) -> int:
    if args.packages_file:
        text = Path(args.packages_file).read_text(encoding="utf-8", errors="ignore")
        packages = parse_package_list(text)
        disabled: list[str] = []
        props = {"ro.product.model": args.model or "离线示例"}
        home_owner = args.home_owner
        brand = args.brand if args.brand != "auto" else detect_brand(set(packages), props)
        plan = build_plan(packages, disabled, brand, args.include_caution, home_owner)
        _print_plan(plan)
        if args.out:
            _save_json(Path(args.out), {"props": props, "packages": packages, "disabled_before": disabled, "plan": plan, "applied": []})
            print(f"\n报告已写入 {args.out}")
        return 0

    client = _client(args)
    print(client.connect())
    props = client.props()
    packages = client.list_packages()
    disabled = client.disabled_packages()
    home_owner = client.home_owner()
    brand = args.brand if args.brand != "auto" else detect_brand(set(packages), props)
    plan = build_plan(packages, disabled, brand, args.include_caution, home_owner)

    print(f"电视: {props.get('ro.product.brand')} {props.get('ro.product.model')} "
          f"Android {props.get('ro.build.version.release')}，共 {len(packages)} 个包，已停用 {len(disabled)} 个")
    if props.get("ro.adb.secure") in ("0", ""):
        print("警告: 这台电视的网络 ADB 没有授权弹窗，局域网内任何设备都能连。做完务必关掉 ADB 调试。")
    boot_files = client.bootvideo_files()
    if boot_files:
        print(f"发现开机广告视频文件 {len(boot_files)} 个，可用 bootad 命令备份后删除。")
    _print_plan(plan)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(args.out) if args.out else BACKUP_DIR / f"{brand}_{props.get('ro.product.model', 'tv')}_{stamp}.json"
    _save_json(out, {
        "created_at": stamp,
        "host": args.host,
        "props": props,
        "packages": packages,
        "disabled_before": disabled,
        "home_owner": home_owner,
        "bootvideo_files": boot_files,
        "plan": plan,
        "applied": [],
    })
    print(f"\n备份和计划已写入 {out}（还原靠它，别删）")
    print(f"下一步: python -m tv_ad_cleaner apply --host {args.host} --plan {out}")
    return 0


def _verify_disabled(client: AdbClient, packages: list[str]) -> list[str]:
    disabled = set(client.disabled_packages())
    return [p for p in packages if p not in disabled]


def cmd_apply(args) -> int:
    data = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    plan = data["plan"]
    targets = [t["package"] for t in plan["targets"]]
    if not targets:
        print("计划里没有可停用的包。")
        return 0
    print(f"将停用 {len(targets)} 个包（只停用、不卸载，可随时还原）。备份文件: {args.plan}")
    if not args.yes:
        answer = input("确认开始？输入 yes 继续: ").strip().lower()
        if answer != "yes":
            print("已取消，没有改动电视。")
            return 1

    client = _client(args)
    print(client.connect())
    home_owner = client.home_owner()
    applied: list[dict] = data.get("applied", [])
    applied_pkgs = {a["package"] for a in applied}
    refused: list[str] = []
    batch_size = max(1, args.batch_size)

    pending = [p for p in targets if p not in applied_pkgs and p != home_owner]
    for start in range(0, len(pending), batch_size):
        batch = pending[start:start + batch_size]
        print(f"\n第 {start // batch_size + 1} 批: {', '.join(batch)}")
        for pkg in batch:
            out = client.disable(pkg)
            method = "disable-user"
            if looks_refused(out) and args.allow_hide:
                out = client.hide(pkg)
                method = "hide"
            applied.append({"package": pkg, "method": method, "output": out.strip()[:200]})
        client.sync()
        still_on = _verify_disabled(client, [p for p in batch])
        # Packages hidden instead of disabled will not appear in -d on some firmware.
        still_on = [p for p in still_on if not client.is_hidden(p)]
        if still_on:
            refused.extend(still_on)
            print(f"警告: 以下包停用后仍在运行（固件可能拒绝停用）: {', '.join(still_on)}")
        else:
            print("本批验证通过。")
        data["applied"] = applied
        _save_json(Path(args.plan), data)
        if start + batch_size < len(pending) and not args.yes:
            print("请在电视上测试: 信号源切 HDMI、音量、打开设置、播放一个应用、遥控器方向键。")
            answer = input("都正常按回车继续，输入 stop 停止: ").strip().lower()
            if answer == "stop":
                print("已停止。已停用的包记录在备份文件里，可用 restore 还原。")
                return 1

    print(f"\n完成: 共处理 {len(applied)} 个包。")
    if refused:
        print(f"被固件拒绝的包: {', '.join(refused)}。可尝试加 --allow-hide 重跑，或在 README 故障排查里看对应品牌说明。")
    print("请重启电视验证开机广告和首页是否干净；确认无误后回到电视设置里关掉 ADB 调试。")
    print(f"还原命令: python -m tv_ad_cleaner restore --host {args.host} --plan {args.plan}")
    return 1 if refused else 0


def cmd_restore(args) -> int:
    data = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    applied = data.get("applied", [])
    originally_disabled = set(data.get("disabled_before", []))
    if not applied:
        print("备份文件里没有已停用的记录，无需还原。")
        return 0
    client = _client(args)
    print(client.connect())
    restored = []
    for item in applied:
        pkg = item["package"]
        if pkg in originally_disabled:
            continue
        if item.get("method") == "hide":
            client.unhide(pkg)
        else:
            client.enable(pkg)
        restored.append(pkg)
    client.sync()
    print(f"已还原 {len(restored)} 个包。请重启电视确认恢复原状。")
    data["applied"] = []
    _save_json(Path(args.plan), data)
    return 0


def cmd_status(args) -> int:
    client = _client(args)
    print(client.connect())
    props = client.props()
    print(f"品牌/型号: {props.get('ro.product.brand')} {props.get('ro.product.model')}")
    print(f"系统: Android {props.get('ro.build.version.release')} (SDK {props.get('ro.build.version.sdk')})")
    print(f"当前桌面: {client.home_owner() or '未知'}")
    print(f"已停用包数量: {len(client.disabled_packages())}")
    if props.get("ro.adb.secure") in ("0", ""):
        print("警告: 网络 ADB 无授权弹窗，做完清理后请关掉 ADB 调试并重启电视。")
    boot_files = client.bootvideo_files()
    if boot_files:
        print(f"开机广告视频文件: {', '.join(boot_files)}")
    return 0


def cmd_bootad(args) -> int:
    client = _client(args)
    print(client.connect())
    if args.restore_dir:
        manifest = Path(args.restore_dir) / "manifest.json"
        entries = json.loads(manifest.read_text(encoding="utf-8"))
        for entry in entries:
            print(client.push(str(Path(args.restore_dir) / entry["local"]), entry["remote"]))
        print("开机广告文件已还原。重启电视确认。")
        return 0
    files = client.bootvideo_files()
    if not files:
        print("没有发现开机广告视频文件（有些机型的开机广告由广告服务包播放，停用广告包即可）。")
        return 0
    print(f"发现 {len(files)} 个开机广告文件: {', '.join(files)}")
    if not args.yes:
        answer = input("将先备份到电脑再删除这些文件。输入 yes 继续: ").strip().lower()
        if answer != "yes":
            print("已取消。")
            return 1
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = BACKUP_DIR / f"bootvideo_{stamp}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for remote in files:
        local_name = remote.replace("/", "_")
        out = client.pull(remote, str(backup_dir / local_name))
        if not (backup_dir / local_name).exists():
            print(f"备份失败，已停止且未删除任何文件: {remote} {out.strip()}")
            return 1
        entries.append({"remote": remote, "local": local_name})
    _save_json(backup_dir / "manifest.json", entries)
    for remote in files:
        client.remove_file(remote)
    client.sync()
    print(f"已备份到 {backup_dir} 并删除开机广告文件。重启电视验证。")
    print(f"还原: python -m tv_ad_cleaner bootad --host {args.host} --restore-dir {backup_dir}")
    return 0


def cmd_profiles(args) -> int:
    for name in list_profiles():
        profile = load_profile(name)
        print(f"{name}: {profile.get('display_name')} 安全 {len(profile.get('safe', []))} / "
              f"谨慎 {len(profile.get('caution', []))} / 禁停 {len(profile.get('never', []))}")
    return 0


def cmd_wizard(args) -> int:
    print("电视广告清理向导（只停用、不卸载、全程可还原）")
    print("先在电视上打开 ADB 调试（各品牌步骤见 README），并记下电视 IP（设置 -> 网络）。")
    host = input("电视 IP 地址: ").strip()
    if not host:
        print("没有输入 IP，已退出。")
        return 1
    args.host = host
    rc = cmd_scan(args)
    if rc != 0:
        return rc
    plans = sorted(BACKUP_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not plans:
        return 1
    args.plan = str(plans[0])
    print("\n上面是清理计划。确认无误后开始分批停用，每批都会让你在电视上测试。")
    return cmd_apply(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tv-ad-cleaner",
        description="国产安卓电视广告清理工具：备份 -> 分批停用广告包 -> 验证 -> 可还原。",
    )
    parser.add_argument("--adb", default="adb", help="adb 可执行文件路径，默认 adb")
    sub = parser.add_subparsers(dest="command", required=True)

    def host_arg(p):
        p.add_argument("--host", required=True, help="电视 IP，如 192.168.1.50")

    p_scan = sub.add_parser("scan", help="体检电视并生成清理计划（不改动电视）")
    p_scan.add_argument("--host", help="电视 IP，如 192.168.1.50")
    p_scan.add_argument("--brand", default="auto", help="品牌配置: auto/xiaomi/hisense/tcl/skyworth/konka/generic")
    p_scan.add_argument("--include-caution", action="store_true", help="把谨慎项也纳入计划")
    p_scan.add_argument("--out", help="备份/计划 JSON 输出路径")
    p_scan.add_argument("--packages-file", help="离线模式: 用 pm list packages 输出文件生成计划")
    p_scan.add_argument("--model", help="离线模式的型号名")
    p_scan.add_argument("--home-owner", help="离线模式的桌面包名")
    p_scan.set_defaults(func=cmd_scan)

    p_apply = sub.add_parser("apply", help="按计划分批停用广告包并验证")
    host_arg(p_apply)
    p_apply.add_argument("--plan", required=True, help="scan 生成的备份/计划 JSON")
    p_apply.add_argument("--batch-size", type=int, default=5, help="每批停用数量，默认 5")
    p_apply.add_argument("--allow-hide", action="store_true", help="停用被固件拒绝时改用 pm hide（老固件）")
    p_apply.add_argument("--yes", action="store_true", help="跳过确认和每批测试提示")
    p_apply.set_defaults(func=cmd_apply)

    p_restore = sub.add_parser("restore", help="按备份还原所有被停用的包")
    host_arg(p_restore)
    p_restore.add_argument("--plan", required=True, help="scan 生成的备份/计划 JSON")
    p_restore.set_defaults(func=cmd_restore)

    p_status = sub.add_parser("status", help="查看电视连接和状态")
    host_arg(p_status)
    p_status.set_defaults(func=cmd_status)

    p_boot = sub.add_parser("bootad", help="处理文件型开机广告（备份后删除/还原）")
    host_arg(p_boot)
    p_boot.add_argument("--restore-dir", help="从备份目录还原开机广告文件")
    p_boot.add_argument("--yes", action="store_true", help="跳过确认")
    p_boot.set_defaults(func=cmd_bootad)

    p_profiles = sub.add_parser("profiles", help="列出品牌配置")
    p_profiles.set_defaults(func=cmd_profiles)

    p_wizard = sub.add_parser("wizard", help="中文交互向导（推荐新手）")
    p_wizard.add_argument("--brand", default="auto")
    p_wizard.add_argument("--include-caution", action="store_true")
    p_wizard.add_argument("--out", default=None)
    p_wizard.add_argument("--packages-file", default=None)
    p_wizard.add_argument("--model", default=None)
    p_wizard.add_argument("--home-owner", default=None)
    p_wizard.add_argument("--batch-size", type=int, default=5)
    p_wizard.add_argument("--allow-hide", action="store_true")
    p_wizard.add_argument("--yes", action="store_true")
    p_wizard.set_defaults(func=cmd_wizard)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if getattr(args, "command", None) == "scan" and not args.host and not args.packages_file:
        print("错误: scan 需要 --host 电视IP，或用 --packages-file 离线生成计划。", file=sys.stderr)
        return 2
    try:
        return args.func(args)
    except AdbError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
