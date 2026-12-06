# 贡献机型配置

包清单必须来自真实电视的实测，禁止照抄其他机型。提交新品牌/机型配置时请包含：

1. 电视品牌、型号、系统版本、固件版本（`getprop ro.product.model`、`ro.build.version.release`、`ro.build.display.id`）。
2. `adb shell pm list packages --user 0` 的完整输出（确认每个包名在你的电视上真实存在）。
3. 分批测试记录：每批停用了哪些包，重启后验证了信号源切 HDMI、音量、设置、播放、遥控器、Wi-Fi。
4. 分级说明：
   - `safe`：广告、统计、推送、演示/酒店等停用无副作用的包。
   - `caution`：停用会影响某个功能（如语音、系统更新、投屏），写明影响。
   - `never`：桌面、信号源、设置、输入法、蓝牙配对等停用会出问题的包，写明后果。
5. 开机广告是包还是文件（如 `/data/local/bootvideo/`），停用后重启验证结果。

配置格式见 `tv_ad_cleaner/profiles/xiaomi.json`。新品牌新建一个 JSON 文件，并在 README 支持列表中补充。

安全底线：不收录需要 root、刷机、卸载系统应用或删除系统文件的方案；所有条目必须能用 `pm enable` 还原（`pm hide` 的机型注明）。
