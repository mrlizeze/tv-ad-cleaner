"""Thin ADB client. The runner is injectable so tests can fake a TV."""

from __future__ import annotations

import re
import subprocess


class AdbError(RuntimeError):
    pass


def _default_runner(cmd: list[str], timeout: int = 30):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


class AdbClient:
    def __init__(self, host: str, adb_path: str = "adb", runner=None, port: int = 5555):
        self.host = host
        self.serial = host if ":" in host else f"{host}:{port}"
        self.adb_path = adb_path
        self.runner = runner or _default_runner

    def _run(self, args: list[str], timeout: int = 30) -> str:
        proc = self.runner([self.adb_path, *args], timeout=timeout)
        out = (proc.stdout or "") + (proc.stderr or "")
        return out

    def connect(self) -> str:
        out = self._run(["connect", self.serial], timeout=20)
        if "connected" not in out.lower() and "already connected" not in out.lower():
            raise AdbError(
                f"连接电视失败: {out.strip()}。请确认电视已开 ADB 调试、IP 正确、电脑和电视在同一 Wi-Fi。"
            )
        state = self.device_state()
        if state == "unauthorized":
            raise AdbError("电视还没有授权：请在电视屏幕上点“始终允许”调试，然后重试。")
        if state != "device":
            raise AdbError(f"电视状态异常: {state or '未找到设备'}。请检查 ADB 开关和 IP。")
        return out.strip()

    def device_state(self) -> str:
        out = self._run(["devices"], timeout=15)
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == self.serial:
                return parts[1]
        return ""

    def shell(self, command: str, timeout: int = 30) -> str:
        return self._run(["-s", self.serial, "shell", command], timeout=timeout)

    def getprop(self, key: str) -> str:
        return self.shell(f"getprop {key}").strip()

    def props(self) -> dict:
        keys = [
            "ro.product.brand",
            "ro.product.manufacturer",
            "ro.product.model",
            "ro.product.device",
            "ro.build.version.release",
            "ro.build.version.sdk",
            "ro.adb.secure",
        ]
        return {k: self.getprop(k) for k in keys}

    def list_packages(self, flags: str = "") -> list[str]:
        out = self.shell(f"pm list packages {flags} --user 0".strip())
        return sorted(
            line[len("package:"):].strip()
            for line in out.splitlines()
            if line.strip().startswith("package:")
        )

    def disabled_packages(self) -> list[str]:
        return self.list_packages("-d")

    def home_owner(self) -> str | None:
        out = self.shell(
            "cmd package resolve-activity --brief -a android.intent.action.MAIN "
            "-c android.intent.category.HOME"
        )
        for line in reversed(out.splitlines()):
            line = line.strip()
            if "/" in line and "." in line.split("/")[0]:
                pkg = line.split("/")[0]
                return None if pkg == "android" else pkg
        return None

    def disable(self, package: str) -> str:
        return self.shell(f"pm disable-user --user 0 {package}")

    def enable(self, package: str) -> str:
        return self.shell(f"pm enable {package}")

    def hide(self, package: str) -> str:
        return self.shell(f"pm hide {package}")

    def unhide(self, package: str) -> str:
        return self.shell(f"pm unhide {package}")

    def is_hidden(self, package: str) -> bool:
        out = self.shell(f"dumpsys package {package}")
        return "hidden=true" in out.replace(" ", "")

    def sync(self) -> None:
        self.shell("sync", timeout=15)

    def reboot(self) -> None:
        self._run(["-s", self.serial, "reboot"], timeout=15)

    def bootvideo_files(self) -> list[str]:
        files: list[str] = []
        for folder in ("/data/local/bootvideo", "/data/local/strbootvideo"):
            out = self.shell(f"ls {folder} 2>/dev/null")
            for name in out.split():
                if name.endswith((".ts", ".zip")) or name == "ts.ini":
                    files.append(f"{folder}/{name}")
        return files

    def pull(self, remote: str, local: str) -> str:
        return self._run(["-s", self.serial, "pull", remote, local], timeout=120)

    def push(self, local: str, remote: str) -> str:
        return self._run(["-s", self.serial, "push", local, remote], timeout=120)

    def remove_file(self, remote: str) -> str:
        return self.shell(f"rm {remote}")


REFUSED_HINTS = ("securityexception", "permission denial", "exception", "error")


def looks_refused(output: str) -> bool:
    lowered = (output or "").lower()
    return any(hint in lowered for hint in REFUSED_HINTS)


def parse_home_component(text: str) -> str | None:
    match = re.search(r"([A-Za-z0-9_.]+)/[A-Za-z0-9_.$]+", text or "")
    return match.group(1) if match else None
