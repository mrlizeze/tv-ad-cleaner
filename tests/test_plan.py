import unittest

from tv_ad_cleaner.plan import build_plan, parse_package_list
from tv_ad_cleaner.profiles import detect_brand

XIAOMI_PACKAGES = [
    "com.miui.systemAdSolution",
    "com.mitv.tvad",
    "com.miui.tv.analytics",
    "com.mitv.tvhome",
    "com.xiaomi.mitv.settings",
    "com.xiaomi.mitv.tvmanager",
    "com.xiaomi.mitv.updateservice",
    "com.example.unknownad",
    "com.tencent.qqmusictv",
]


class PlanTests(unittest.TestCase):
    def test_parse_package_list(self):
        text = "package:com.a.b\npackage:com.c.d\n"
        self.assertEqual(parse_package_list(text), ["com.a.b", "com.c.d"])

    def test_detect_brand_xiaomi(self):
        self.assertEqual(detect_brand(set(XIAOMI_PACKAGES), {}), "xiaomi")

    def test_plan_safe_only_by_default(self):
        plan = build_plan(XIAOMI_PACKAGES, [], "xiaomi", home_owner="com.mitv.tvhome")
        targets = {t["package"] for t in plan["targets"]}
        self.assertIn("com.miui.systemAdSolution", targets)
        self.assertIn("com.mitv.tvad", targets)
        self.assertNotIn("com.xiaomi.mitv.tvmanager", targets)
        caution = {t["package"] for t in plan["caution_available"]}
        self.assertIn("com.xiaomi.mitv.tvmanager", caution)
        self.assertNotIn("com.mitv.tvhome", targets)
        self.assertIn("com.example.unknownad", plan["unknown_candidates"])

    def test_plan_include_caution(self):
        plan = build_plan(XIAOMI_PACKAGES, [], "xiaomi", include_caution=True, home_owner="com.mitv.tvhome")
        targets = {t["package"] for t in plan["targets"]}
        self.assertIn("com.xiaomi.mitv.tvmanager", targets)

    def test_plan_skips_already_disabled(self):
        plan = build_plan(XIAOMI_PACKAGES, ["com.mitv.tvad"], "xiaomi")
        targets = {t["package"] for t in plan["targets"]}
        self.assertNotIn("com.mitv.tvad", targets)


if __name__ == "__main__":
    unittest.main()
