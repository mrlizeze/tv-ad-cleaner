import unittest
from types import SimpleNamespace

from tv_ad_cleaner.adb import AdbClient


class FakeTv:
    """Simulates a Xiaomi TV over ADB."""

    def __init__(self):
        self.packages = {
            "com.miui.systemAdSolution",
            "com.mitv.tvad",
            "com.mitv.tvhome",
            "com.xiaomi.mitv.settings",
        }
        self.disabled = set()
        self.props = {
            "ro.product.brand": "Xiaomi",
            "ro.product.model": "MiTV-TEST",
            "ro.build.version.release": "11",
            "ro.adb.secure": "1",
        }

    def run(self, cmd, timeout=30):
        text = " ".join(cmd)
        if "connect" in cmd:
            return SimpleNamespace(stdout="connected to 192.168.1.50:5555", stderr="", returncode=0)
        if cmd[1] == "devices":
            return SimpleNamespace(stdout="192.168.1.50:5555\tdevice\n", stderr="", returncode=0)
        shell_cmd = cmd[-1]
        if shell_cmd.startswith("getprop "):
            return SimpleNamespace(stdout=self.props.get(shell_cmd.split()[1], ""), stderr="", returncode=0)
        if shell_cmd.startswith("pm list packages -d"):
            out = "\n".join(f"package:{p}" for p in sorted(self.disabled))
            return SimpleNamespace(stdout=out, stderr="", returncode=0)
        if shell_cmd.startswith("pm list packages"):
            out = "\n".join(f"package:{p}" for p in sorted(self.packages))
            return SimpleNamespace(stdout=out, stderr="", returncode=0)
        if shell_cmd.startswith("pm disable-user"):
            pkg = shell_cmd.split()[-1]
            self.disabled.add(pkg)
            return SimpleNamespace(stdout=f"Package {pkg} new state: disabled-user", stderr="", returncode=0)
        if shell_cmd.startswith("pm enable"):
            pkg = shell_cmd.split()[-1]
            self.disabled.discard(pkg)
            return SimpleNamespace(stdout=f"Package {pkg} new state: enabled", stderr="", returncode=0)
        if "resolve-activity" in shell_cmd:
            return SimpleNamespace(stdout="com.mitv.tvhome/.MainActivity", stderr="", returncode=0)
        if shell_cmd.startswith("ls /data/local/bootvideo"):
            return SimpleNamespace(stdout="bootvideo.ts ts.ini", stderr="", returncode=0)
        if shell_cmd.startswith("ls "):
            return SimpleNamespace(stdout="", stderr="", returncode=0)
        return SimpleNamespace(stdout="", stderr="", returncode=0)


class AdbFakeTests(unittest.TestCase):
    def setUp(self):
        self.tv = FakeTv()
        self.client = AdbClient("192.168.1.50", runner=self.tv.run)

    def test_connect_and_props(self):
        self.client.connect()
        self.assertEqual(self.client.props()["ro.product.model"], "MiTV-TEST")

    def test_disable_verify_restore(self):
        self.client.connect()
        self.client.disable("com.mitv.tvad")
        self.assertIn("com.mitv.tvad", self.client.disabled_packages())
        self.client.enable("com.mitv.tvad")
        self.assertNotIn("com.mitv.tvad", self.client.disabled_packages())

    def test_home_owner(self):
        self.assertEqual(self.client.home_owner(), "com.mitv.tvhome")

    def test_bootvideo_files(self):
        files = self.client.bootvideo_files()
        self.assertIn("/data/local/bootvideo/bootvideo.ts", files)
        self.assertIn("/data/local/bootvideo/ts.ini", files)


if __name__ == "__main__":
    unittest.main()
