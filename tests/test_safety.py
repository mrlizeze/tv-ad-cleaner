import unittest

from tv_ad_cleaner.safety import deny_reason, guard_targets, is_launcher_like


class SafetyTests(unittest.TestCase):
    def test_core_packages_denied(self):
        self.assertIsNotNone(deny_reason("com.android.systemui"))
        self.assertIsNotNone(deny_reason("com.android.settings"))
        self.assertIsNotNone(deny_reason("com.android.packageinstaller"))
        self.assertIsNotNone(deny_reason("com.mediatek.tis"))

    def test_providers_denied_except_allowlist(self):
        self.assertIsNotNone(deny_reason("com.android.providers.media"))
        self.assertIsNone(deny_reason("com.android.providers.calendar"))

    def test_settings_like_denied(self):
        self.assertIsNotNone(deny_reason("com.xiaomi.mitv.settings"))
        self.assertIsNotNone(deny_reason("com.sohu.inputmethod.sogou.tv"))

    def test_ad_packages_allowed(self):
        self.assertIsNone(deny_reason("com.miui.systemAdSolution"))
        self.assertIsNone(deny_reason("com.tianci.ad"))
        self.assertIsNone(deny_reason("com.tcl.bootadservice"))

    def test_invalid_name_denied(self):
        self.assertIsNotNone(deny_reason("com.foo; rm -rf /"))
        self.assertIsNotNone(deny_reason("notapackage"))

    def test_launcher_like(self):
        self.assertTrue(is_launcher_like("com.mitv.tvhome"))
        self.assertTrue(is_launcher_like("com.tcl.cyberui"))
        self.assertTrue(is_launcher_like("com.coocaa.aigc.home"))
        self.assertFalse(is_launcher_like("com.mitv.tvhome.michannel"))
        self.assertFalse(is_launcher_like("com.google.android.leanbacklauncher.recommendations"))
        self.assertFalse(is_launcher_like("com.tianci.ad"))

    def test_guard_skips_home_owner(self):
        allowed, skipped = guard_targets(
            ["com.tianci.ad", "com.coocaa.aigc.home"], home_owner="com.coocaa.aigc.home"
        )
        self.assertEqual(allowed, ["com.tianci.ad"])
        self.assertEqual(len(skipped), 1)


if __name__ == "__main__":
    unittest.main()
