import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "tools"))

import build_database  # noqa: E402


class TestItemBankManager(unittest.TestCase):
    def test_sample_database_validates(self):
        sample_path = os.path.join(REPO_ROOT, "examples", "sample-database.json")
        with open(sample_path, "r", encoding="utf-8") as f:
            db = json.load(f)
        errors = build_database.validate_database(db)
        self.assertEqual(errors, [])
        self.assertEqual(len(db["questions"]), 4)

    def test_parse_aiken_handles_bom_crlf_and_dot_or_paren(self):
        raw = "\ufeffDomanda uno?\r\nA. Prima\r\nB) Seconda\r\nANSWER: A\r\n\r\nDomanda due?\r\nA) Alfa\r\nB) Beta\r\nANSWER: B\r\n"
        parsed = build_database.parse_aiken(raw)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["answer"], "A")
        self.assertEqual(parsed[1]["options"]["B"], "Beta")

    def test_build_and_merge_with_analysis(self):
        with open(os.path.join(REPO_ROOT, "examples", "sample-aiken.txt"), "r", encoding="utf-8") as f:
            items = build_database.parse_aiken(f.read())

        mock_analysis = {
            "n_analyzed": 30,
            "config": {"profile": "dossier_6_2"},
            "items": [
                {
                    "item_id": "Q01",
                    "n": 30,
                    "correct": 30,
                    "P": 1.0,
                    "difficulty_1_minus_P": 0.0,
                    "D": 0.0,
                    "r_pb_total": None,
                    "r_pb_corrected": None,
                    "DP_4pq": 0.0,
                    "explicit_omissions": 0,
                }
            ],
            "distractors": [
                {"item_id": "Q01", "option": "A", "is_key": True, "count": 30, "proportion_all_analyzed": 1.0, "p_upper": 1.0, "p_lower": 1.0},
                {"item_id": "Q01", "option": "B", "is_key": False, "count": 0, "proportion_all_analyzed": 0.0, "p_upper": 0.0, "p_lower": 0.0},
            ],
        }
        mapping = {"Q01": 2}
        db = build_database.build_or_merge_database(
            aiken_items=items,
            database_name="Test Bank",
            analysis_data=mock_analysis,
            battery_id="2026-02-01_test",
            battery_name="Test Feb",
            battery_date="2026-02-01",
            mapping_data=mapping,
        )
        self.assertEqual(build_database.validate_database(db), [])
        self.assertEqual(db["questions"][1]["ctt_status"], "valid")
        self.assertIsNone(db["questions"][1]["item_analysis"][0]["r_pb_corrected"])
        self.assertEqual(db["questions"][0]["ctt_status"], "untested")

        # Merge same Aiken + new battery for Q01 -> item 1
        db2 = build_database.build_or_merge_database(
            aiken_items=items,
            database_name="Test Bank",
            analysis_data=mock_analysis,
            battery_id="2026-03-01_test",
            battery_name="Test Mar",
            battery_date="2026-03-01",
            mapping_data={"Q01": 1},
            existing_db=db,
        )
        self.assertEqual(build_database.validate_database(db2), [])
        self.assertEqual(len(db2["questions"]), 4)
        self.assertEqual(len(db2["batteries"]), 2)
        self.assertEqual(db2["questions"][0]["ctt_status"], "valid")

    def test_validation_catches_invalid_fields(self):
        sample_path = os.path.join(REPO_ROOT, "examples", "sample-database.json")
        with open(sample_path, "r", encoding="utf-8") as f:
            db = json.load(f)
        db["questions"][0]["answer"] = "Z"
        db["questions"][0]["item_analysis"][0]["P"] = 1.5
        errs = build_database.validate_database(db)
        self.assertTrue(any("answer" in e for e in errs))
        self.assertTrue(any("out of [0,1]" in e for e in errs))

    def test_cli_build_sample(self):
        with tempfile.NamedTemporaryFile(suffix=".json") as tmp:
            proc = subprocess.run(
                [
                    sys.executable,
                    os.path.join(REPO_ROOT, "tools", "build_database.py"),
                    "--aiken",
                    os.path.join(REPO_ROOT, "examples", "sample-aiken.txt"),
                    "--output",
                    tmp.name,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_duplicate_stem_with_different_options_preserved(self):
        raw = "Stesso stem?\nA) Uno\nB) Due\nANSWER: A\n\nStesso stem?\nA) Uno,\nB) Due\nANSWER: A\n"
        items = build_database.parse_aiken(raw)
        db = build_database.build_or_merge_database(items, database_name="Dup Test")
        self.assertEqual(build_database.validate_database(db), [])
        self.assertEqual(len(db["questions"]), 2)

    def test_html_security_no_unsafe_dom_sinks_or_real_course_data(self):
        html_path = os.path.join(REPO_ROOT, "index.html")
        with open(html_path, "r", encoding="utf-8") as f:
            html = f.read()
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
            self.assertNotIn(forbidden, html)
        for private_term in ("Pedagogia Speciale", "Séguin", "Zavalloni", "Canevaro"):
            self.assertNotIn(private_term, html)


if __name__ == "__main__":
    unittest.main()
