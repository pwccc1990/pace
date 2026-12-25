"""配置读取测试：python3 -m unittest tests.test_config -v（在 pace 目录下运行）"""
import json
import os
import sys
import tempfile
import unittest

TMP = tempfile.mkdtemp(prefix="pace_cfg_test_")
os.environ["PACE_DATA_DIR"] = TMP
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import config, llm  # noqa: E402


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.path = os.path.join(TMP, f"config_{self._testMethodName}.json")
        os.environ["PACE_CONFIG"] = self.path
        if os.path.exists(self.path):
            os.remove(self.path)

    def tearDown(self):
        os.environ.pop("PACE_CONFIG", None)

    def _write(self, data, bump=10):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        st = os.stat(self.path)
        os.utime(self.path, (st.st_atime + bump, st.st_mtime + bump))

    def test_missing_file_uses_defaults(self):
        self.assertFalse(llm.enabled())
        info = llm.model_info()
        self.assertEqual(info["model"], "deepseek-chat")
        self.assertEqual(info["base_url"], "https://api.deepseek.com/v1")
        self.assertFalse(info["enabled"])

    def test_placeholder_key_stays_disabled(self):
        self._write({"llm": {"api_key": "sk-..."}})
        self.assertFalse(llm.enabled())
        self.assertEqual(llm.model_name(), "deepseek-chat")

    def test_enabled_flag_false_disables_even_with_key(self):
        self._write({"llm": {"enabled": False, "api_key": "sk-real-key"}})
        self.assertFalse(llm.enabled())

    def test_reads_model_info_from_file(self):
        self._write({"llm": {"api_key": " sk-real-key ", "base_url": "https://api.example.com/v2/",
                             "model": "qwen-plus", "temperature": 0.5, "timeout": 3, "max_tokens": 400}})
        self.assertTrue(llm.enabled())
        cfg = config.llm_settings()
        self.assertEqual(cfg["api_key"], "sk-real-key")
        self.assertEqual(llm.model_name(), "qwen-plus")
        self.assertEqual(llm._base_url(), "https://api.example.com/v2")
        self.assertEqual(llm._timeout(), 3.0)
        self.assertEqual(cfg["temperature"], 0.5)
        self.assertEqual(cfg["max_tokens"], 400)
        info = llm.model_info()
        self.assertNotIn("api_key", info)

    def test_hot_reload_after_edit(self):
        self._write({"llm": {"api_key": "", "model": "m1"}})
        self.assertFalse(llm.enabled())
        self.assertEqual(llm.model_name(), "m1")
        self._write({"llm": {"api_key": "sk-abc", "model": "m2"}})
        self.assertTrue(llm.enabled())
        self.assertEqual(llm.model_name(), "m2")
        self._write({"llm": {"api_key": "", "model": "m3"}})
        self.assertFalse(llm.enabled())
        self.assertEqual(llm.model_name(), "m3")

    def test_partial_config_merges_defaults(self):
        self._write({"llm": {"api_key": "sk-abc"}})
        cfg = config.llm_settings()
        self.assertEqual(cfg["model"], "deepseek-chat")
        self.assertEqual(cfg["temperature"], 0.2)
        self.assertEqual(cfg["timeout"], 8)

    def test_bad_json_keeps_last_good_and_reports_error(self):
        self._write({"llm": {"api_key": "sk-good", "model": "good-model"}})
        self.assertTrue(llm.enabled())
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("{ not valid json")
        st = os.stat(self.path)
        os.utime(self.path, (st.st_atime + 20, st.st_mtime + 20))
        self.assertTrue(llm.enabled())
        self.assertEqual(llm.model_name(), "good-model")
        self.assertTrue(config.last_error())

    def test_shipped_config_is_disabled_by_default(self):
        os.environ.pop("PACE_CONFIG", None)
        shipped = os.path.join(ROOT, "config.json")
        with open(shipped, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["llm"]["api_key"], "")
        self.assertIn("model", data["llm"])


if __name__ == "__main__":
    unittest.main()
