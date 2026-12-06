"""Build a cleanup plan from a TV's package list and a brand profile."""

from __future__ import annotations

from .profiles import load_profile, profile_packages
from .safety import deny_reason, guard_targets, is_launcher_like

AD_KEYWORDS = ("advert", "analytics", "telemetry", "recommend", "push", "statistic", "adsdk")
_AD_FALSE_POSITIVES = {"download", "upload", "shadow", "reload", "payload", "admin", "adapter"}


def _looks_like_ad(package: str) -> bool:
    lowered = package.lower()
    if any(k in lowered for k in AD_KEYWORDS):
        return True
    for segment in lowered.split("."):
        if segment in _AD_FALSE_POSITIVES:
            continue
        if segment in ("ad", "ads") or segment.endswith("ad") or segment.startswith("adserv"):
            return True
    return False


def parse_package_list(text: str) -> list[str]:
    packages = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("package:"):
            packages.append(line[len("package:"):].split()[0])
        elif line and " " not in line and "." in line:
            packages.append(line)
    return sorted(set(packages))


def build_plan(
    packages: list[str],
    disabled: list[str],
    brand: str,
    include_caution: bool = False,
    home_owner: str | None = None,
) -> dict:
    profile = load_profile(brand)
    installed = set(packages)
    already_disabled = set(disabled)
    safe = profile_packages(profile, "safe")
    caution = profile_packages(profile, "caution")
    never = profile_packages(profile, "never")

    targets: list[dict] = []
    for tier, mapping in (("safe", safe), ("caution", caution)):
        if tier == "caution" and not include_caution:
            continue
        for pkg, desc in mapping.items():
            if pkg in installed and pkg not in already_disabled:
                targets.append({"package": pkg, "tier": tier, "desc": desc})

    allowed, skipped = guard_targets([t["package"] for t in targets], home_owner)
    allowed_set = set(allowed)
    targets = [t for t in targets if t["package"] in allowed_set]

    caution_available = [
        {"package": pkg, "desc": desc}
        for pkg, desc in caution.items()
        if pkg in installed and pkg not in already_disabled and pkg not in allowed_set
        and not deny_reason(pkg) and not is_launcher_like(pkg)
    ] if not include_caution else []

    known = set(safe) | set(caution) | set(never)
    unknown_candidates = [
        pkg
        for pkg in sorted(installed)
        if pkg not in known
        and pkg not in already_disabled
        and _looks_like_ad(pkg)
        and not deny_reason(pkg)
        and not is_launcher_like(pkg)
    ]

    return {
        "brand": brand,
        "brand_name": profile.get("display_name", brand),
        "include_caution": include_caution,
        "home_owner": home_owner,
        "targets": targets,
        "caution_available": caution_available,
        "skipped": skipped,
        "unknown_candidates": unknown_candidates,
        "never_present": sorted(p for p in never if p in installed),
    }
