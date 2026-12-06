# 快速上手：今晚就能试

不用等 GitHub。下载 zip 解压后，按下面 5 步走，全程只停用、不卸载，随时能还原。

## 准备

- 电脑和电视连同一个 Wi-Fi。
- 电脑装 Python 3.10+ 和 ADB（Android SDK Platform Tools）：https://developer.android.com/tools/releases/platform-tools?hl=zh-cn
- 终端里 `adb version` 能输出版本号。

## 1. 电视打开 ADB 调试

- 小米/Redmi：设置 -> 关于，连按“产品型号”进开发者模式；设置 -> 账号与安全，打开“ADB 调试”。
- TCL/雷鸟：设置 -> 关于 -> 本机信息，快速按“上、下、左、右”，底部“更多”里打开 ADB（别按到商场模式）。
- 创维/酷开：设置 -> 本机信息，按“上上、下下、左左、右右”进工厂菜单，高级设置 -> 其他 -> 打开 ADB，只改这一项。
- 海信/Vidda 国行：设置里找“USB 调试/ADB 调试”；找不到再看 README 的工厂模式说明，不确定先拍照问人。
- 通用 Android TV：设置 -> 设备偏好设置 -> 关于，连按“内部版本号”7 次，开发者选项里打开“USB 调试”。

记下电视 IP（设置 -> 网络）。首次连接时电视弹授权框，选“始终允许”。

## 2. 体检生成计划（不改动电视）

```bash
cd tv-ad-cleaner
python -m tv_ad_cleaner scan --host <电视IP>
```

看报告：安全项是将停用的广告包，谨慎项默认不停（语音、系统更新、电视管家等）。备份和计划在 `backups/`，别删。

把这一步的输出截图或 `backups/` 里的 JSON 发给 Roman，可以帮你按机型再核对一遍清单。

## 3. 分批停用

```bash
python -m tv_ad_cleaner apply --host <电视IP> --plan backups/<上一步的json>
```

每批停 5 个，停完自动验证，并让你在电视上测试信号源、音量、设置、播放、遥控器。都正常再继续。

新手可用向导：Windows 双击 `run.bat`，或运行 `python -m tv_ad_cleaner wizard`。

## 4. 重启验证并关 ADB

重启电视，确认开机广告和首页是否干净。确认无误后回到电视设置关掉 ADB 调试，再重启一次。

## 5. 不满意就还原

```bash
python -m tv_ad_cleaner restore --host <电视IP> --plan backups/<备份json>
```

还原后重启电视即恢复原状。个别功能没了也可以单独恢复：`adb shell pm enable <包名>`。

## 常见卡点

- 连接不上：查 ADB 开关、IP、同一 Wi-Fi；`adb devices` 应显示 `device`，`unauthorized` 是电视还没点允许。
- 开机广告还在：试 `python -m tv_ad_cleaner bootad --host <电视IP>`（文件型广告，先备份后删除）。
- 停用被拒绝：加 `--allow-hide` 重跑 apply。
- 首页推荐行还在：那是桌面自带内容，需要换干净桌面，见 README“换桌面”一节，先装新桌面再动旧桌面。
