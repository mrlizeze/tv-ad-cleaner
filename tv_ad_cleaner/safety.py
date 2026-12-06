"""Safety rules: packages this tool will never disable.

The rules are deliberately conservative. A package that is merely unknown is
never touched automatically; a package on the denylist is refused even if a
profile or a hand-edited plan asks for it.
"""

from __future__ import annotations

import re

PACKAGE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")

# Core Android / TV middleware. Disabling one of these can stop the TV from
# booting or kill HDMI inputs, the remote, or Settings.
CORE_DENY = {
    "android",
    "android.ext.services",
    "android.ext.shared",
    "com.android.systemui",
    "com.android.settings",
    "com.android.tv.settings",
    "com.android.shell",
    "com.android.phone",
    "com.android.bluetooth",
    "com.android.packageinstaller",
    "com.google.android.packageinstaller",
    "com.android.permissioncontroller",
    "com.google.android.permissioncontroller",
    "com.android.ext.services",
    "com.android.ext.shared",
    "com.google.android.ext.services",
    "com.google.android.ext.shared",
    "com.android.modulemetadata",
    "com.google.android.modulemetadata",
    "com.android.location.fused",
    "com.android.sdksandbox",
    "com.google.android.sdksandbox",
    "com.cltv.mal",
    "com.mediatek.tis",
    "com.mediatek.tv.service",
    "com.mediatek.tv.agent",
    "com.google.android.tv.remote.service",
}

# Content providers are core, except these four which no TV feature uses.
PROVIDER_ALLOW = {
    "com.android.providers.calendar",
    "com.android.providers.contacts",
    "com.android.providers.userdictionary",
    "com.android.providers.blockednumber",
}

DENY_SUBSTRINGS = (
    "inputmethod",
    "packageinstaller",
    "permissioncontroller",
    "systemui",
    "bluetooth",
    "tvinput",
    "settings",
    ".setting",
)

# Recommendation services that look launcher-adjacent but are safe services.
LAUNCHER_SAFE_EXCEPTIONS = {
    "com.google.android.leanbacklauncher.recommendations",
    "com.google.android.tvrecommendations",
}

LAUNCHER_HINTS = ("launcher", "tvhome", "cyberui", "leanbacklauncher")


def is_valid_package_name(name: str) -> bool:
    return bool(PACKAGE_RE.match(name or ""))


def deny_reason(package: str) -> str | None:
    """Return why a package must never be disabled, or None if allowed."""
    if not is_valid_package_name(package):
        return "不是合法的包名"
    if package in CORE_DENY:
        return "核心系统包，停用可能导致无法开机或遥控器/信号源失效"
    if package.startswith("com.android.providers.") and package not in PROVIDER_ALLOW:
        return "系统内容提供者，停用可能导致系统异常"
    if package.startswith("com.google.android.overlay.modules"):
        return "系统模块覆盖包，停用可能导致无法开机"
    lowered = package.lower()
    for hint in DENY_SUBSTRINGS:
        if hint in lowered:
            return f"包名含 {hint}，疑似设置/输入法/蓝牙/信号源等关键组件"
    return None


def is_launcher_like(package: str) -> bool:
    if package in LAUNCHER_SAFE_EXCEPTIONS:
        return False
    segments = package.lower().split(".")
    if any(seg == "launcher" or seg.endswith("launcher") for seg in segments):
        return True
    # A launcher package ends with its home component (tvhome, home, cyberui).
    # Content rows living under a launcher namespace (e.g. tvhome.michannel)
    # are not the launcher itself.
    return segments[-1] in ("tvhome", "home", "cyberui", "leanbacklauncher")


def guard_targets(
    targets: list[str], home_owner: str | None
) -> tuple[list[str], list[dict]]:
    """Split targets into (allowed, skipped-with-reason)."""
    allowed: list[str] = []
    skipped: list[dict] = []
    for pkg in targets:
        reason = deny_reason(pkg)
        if reason:
            skipped.append({"package": pkg, "reason": reason})
            continue
        if home_owner and pkg == home_owner:
            skipped.append(
                {"package": pkg, "reason": "当前桌面（Home）应用，未装替代桌面时不能停用"}
            )
            continue
        if is_launcher_like(pkg):
            skipped.append(
                {"package": pkg, "reason": "疑似桌面应用，本工具默认不停用桌面"}
            )
            continue
        allowed.append(pkg)
    return allowed, skipped
