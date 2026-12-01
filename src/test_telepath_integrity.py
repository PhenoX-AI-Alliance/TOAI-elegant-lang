import unittest
from pathlib import Path
import json


class TestTelepathIntegrity(unittest.TestCase):
    def setUp(self):
        self.base_dir = Path(__file__).resolve().parents[1]
        self.dict_path = self.base_dir / "lexicon" / "core_lexicon.json"
        self.macro_path = self.base_dir / "lexicon" / "macro_lexicon.json"
        self.spec_path = self.base_dir / "spec" / "SPEC_v5.5_CANONICAL.md"
        self.corpus_path = self.base_dir / "corpus" / "dialogues.jsonl"

    def test_files_exist(self):
        self.assertTrue(self.dict_path.is_file(), f"Missing dict at {self.dict_path}")
        self.assertTrue(self.macro_path.is_file(), f"Missing macro dict at {self.macro_path}")
        self.assertTrue(self.spec_path.is_file(), f"Missing canonical spec at {self.spec_path}")
        self.assertTrue(self.corpus_path.is_file(), f"Missing corpus at {self.corpus_path}")

    def test_dict_syntax(self):
        data = json.loads(self.dict_path.read_text(encoding="utf-8"))
        self.assertIn("lexicon", data)
        self.assertEqual(len(data["lexicon"]), 256)

    def test_macro_cap_and_syntax(self):
        data = json.loads(self.macro_path.read_text(encoding="utf-8"))
        self.assertIn("macros", data)
        self.assertLessEqual(len(data["macros"]), 256)


if __name__ == "__main__":
    unittest.main()
