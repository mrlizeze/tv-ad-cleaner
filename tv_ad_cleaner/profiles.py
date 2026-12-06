"""Brand profiles: tiered package lists (safe / caution / never)."""

from __future__ import annotations

import json
from pathlib import Path

PROFILE_DIR = Path(__file__).parent / "profiles"


def list_profiles() -> list[str]:
    return sorted(p.stem for p in PROFILE_DIR.glob("*.json"))


def load_profile(name: str) -> dict:
    path = PROFILE_DIR / f"{name}.json"
    if not path.exists():
        raise ValueError(f"未知品牌配置: {name}（可用: {', '.join(list_profiles())}）")
    return json.loads(path.read_text(encoding="utf-8"))


def profile_packages(profile: dict, tier: str) -> dict[str, str]:
    """Return {package: description} for a tier."""
    return {item["package"]: item.get("desc", "") for item in profile.get(tier, [])}


def detect_brand(packages: set[str], props: dict | None = None) -> str:
    """Guess the brand profile from installed package prefixes and props."""
    props = props or {}
    brand_text = " ".join(
        str(props.get(k, "")) for k in ("ro.product.brand", "ro.product.manufacturer", "ro.product.model")
    ).lower()
    best, best_score = "generic", 0
    for name in list_profiles():
        if name == "generic":
            continue
        profile = load_profile(name)
        score = 0
        for prefix in profile.get("detect_prefixes", []):
            score += sum(1 for p in packages if p.startswith(prefix))
        for keyword in profile.get("detect_keywords", []):
            if keyword.lower() in brand_text:
                score += 50
        if score > best_score:
            best, best_score = name, score
    return best
