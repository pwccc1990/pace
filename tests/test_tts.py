"""本机语音合成测试：python3 -m unittest tests.test_tts -v（在 pace 目录下运行）"""
import os
import sys
import tempfile
import unittest

if "PACE_DATA_DIR" not in os.environ:
    os.environ["PACE_DATA_DIR"] = tempfile.mkdtemp(prefix="pace_tts_test_")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import tts  # noqa: E402


class TtsTest(unittest.TestCase):
    def test_wpm_mapping(self):
        self.assertEqual(tts.wpm_of(1.0), 178)
        self.assertLess(tts.wpm_of(0.8), tts.wpm_of(1.0))
        self.assertEqual(tts.wpm_of("bad"), round(178 * 0.95))
        self.assertEqual(tts.wpm_of(5), int(round(178 * 1.25)))

    def test_pick_voice_skips_novelty(self):
        if not tts.available():
            self.skipTest("本机没有 say 命令")
        us = tts.pick_voice("us")
        uk = tts.pick_voice("uk")
        self.assertTrue(us, "应能挑到一个美音语音")
        self.assertFalse(tts.BLOCKED & {us}, f"不应挑到彩蛋语音：{us}")
        # 本机同时有 Samantha 与 Daniel 时应选中它们
        self.assertTrue(us.startswith("Samantha"), us)
        self.assertTrue(uk.startswith("Daniel"), uk)

    def test_synthesize_m4a_and_cache(self):
        if not tts.available():
            self.skipTest("本机没有 say 命令")
        path, created = tts.synthesize("Good morning. I would like a cup of coffee.", "us", 0.9)
        self.assertTrue(created)
        self.assertTrue(os.path.isfile(path))
        with open(path, "rb") as f:
            head = f.read(12)
        self.assertIn(b"ftyp", head, "输出应是 m4a 容器")
        path2, created2 = tts.synthesize("Good morning.  I would like a cup of coffee.", "us", 0.9)
        self.assertFalse(created2)
        self.assertEqual(path, path2)
        self.assertEqual(os.path.getsize(path), os.path.getsize(path2))

    def test_empty_text_rejected(self):
        with self.assertRaises(ValueError):
            tts.synthesize("   ", "us", 0.9)


if __name__ == "__main__":
    unittest.main()
