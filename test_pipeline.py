import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from pipeline import validate


class PipelineTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / "input.csv"
        self.output = Path(folder.name) / "table.csv"

    def write(self, rows, header="cert,quarter,label"):
        self.source.write_text(header + "\n" + rows, encoding="utf-8")

    def validate(self):
        return validate(self.source, "cert", "quarter", "label", date(2025, 3, 31))

    def test_valid_input_sorted_and_bank_id_retained(self):
        self.write("002,2024-03-31,1\n001,2023-12-31,0\n")
        self.assertEqual(self.validate(), [
            ("001", "2023-12-31", 2023, 4, 0), ("002", "2024-03-31", 2024, 1, 1)
        ])

    def test_invalid_inputs(self):
        for rows, error in [
            ("1,2024-03-31,0\n1,2024-03-31,1\n", "Duplicate"),
            ("1,2024-06-30,0\n", "lacks 365"),
            ("1,2024-03-31,2\n", "binary"),
            ("1,2024-03-30,0\n", "quarter-end"),
            (",2024-03-31,0\n", "bank ID"),
            ("", "no bank-quarter"),
        ]:
            with self.subTest(rows=rows):
                self.write(rows)
                with self.assertRaisesRegex(ValueError, error):
                    self.validate()

    def test_missing_column(self):
        self.write("1,2024-03-31,0\n", header="cert,quarter,outcome")
        with self.assertRaisesRegex(ValueError, "Missing input columns"):
            self.validate()

    def test_cli_repeatable_and_preserves_last_good_output(self):
        command = [sys.executable, str(Path(__file__).with_name("pipeline.py")),
                   "--source", str(self.source), "--output", str(self.output),
                   "--cutoff", "2025-03-31", "--bank-column", "cert",
                   "--date-column", "quarter", "--label-column", "label"]
        self.write("001,2024-03-31,1\n")
        subprocess.run(command, check=True, capture_output=True)
        expected = self.output.read_bytes()
        subprocess.run(command, check=True, capture_output=True)
        self.assertEqual(expected, self.output.read_bytes())
        self.write("001,2024-03-31,3\n")
        self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
        self.assertEqual(expected, self.output.read_bytes())


if __name__ == "__main__":
    unittest.main()
