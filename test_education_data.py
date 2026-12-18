import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).with_name("education_data.py")


class EducationDataTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name)
        self.db = self.path / "data.db"

    def csv_file(self, name, columns, rows):
        path = self.path / name
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def run_cli(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, str(CLI), "--db", str(self.db), *map(str, args)],
            text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
        return json.loads(result.stdout) if success else result.stderr

    def test_outcomes_across_years_and_levels(self):
        columns = ["dataset", "year", "division", "school", "metric",
                   "subgroup", "dimensions", "value", "source"]
        rows = [
            dict(dataset="SOL", year="2022-23", division="01", school="001",
                 metric="pass rate", subgroup="all", dimensions='{"subject":"reading","grade":3}',
                 value="75", source="source 1"),
            dict(dataset="SOL", year="2023-24", division="01", school="001",
                 metric="pass rate", subgroup="all", dimensions='{"grade":3,"subject":"reading"}',
                 value="suppressed", source="source 2"),
            dict(dataset="SOL", year="2023-24", division="01", school="",
                 metric="pass rate", subgroup="all", dimensions="{}",
                 value="80", source="source 2"),
            dict(dataset="longitudinal", year="2023", division="", school="",
                 metric="completion", subgroup="", dimensions="{}",
                 value="90", source="source 3"),
        ]
        path = self.csv_file("outcomes.csv", columns, rows)
        self.assertEqual(self.run_cli("import-outcomes", path), {"rows_read": 4})
        result = self.run_cli("outcomes", "--dataset", "SOL", "--division", "01", "--school", "001")
        self.assertEqual([row["value"] for row in result], ["75", "suppressed"])
        self.assertEqual(result[0]["dimensions"], {"grade": 3, "subject": "reading"})
        self.assertEqual(len(self.run_cli("outcomes", "--school", "")), 2)
        self.assertEqual(len(self.run_cli("outcomes", "--dataset", "longitudinal")), 1)

        rows[0]["dimensions"] = '{"grade":3,"subject":"reading"}'
        rows[0]["value"] = "76"
        self.csv_file("outcomes.csv", columns, rows[:1])
        self.run_cli("import-outcomes", path)
        self.assertEqual(self.run_cli("outcomes", "--year", "2022-23")[0]["value"], "76")
        self.assertEqual(len(self.run_cli("outcomes")), 4)

    def test_invalid_import_rolls_back(self):
        columns = ["dataset", "year", "division", "school", "metric", "value", "source", "dimensions"]
        rows = [
            dict(dataset="SOL", year="2024", division="01", school="", metric="pass",
                 value="80", source="source", dimensions="{}"),
            dict(dataset="SOL", year="2024", division="", school="001", metric="pass",
                 value="80", source="source", dimensions="{}"),
        ]
        path = self.csv_file("bad.csv", columns, rows)
        self.assertIn("school requires a division", self.run_cli("import-outcomes", path, success=False))
        self.assertEqual(self.run_cli("outcomes"), [])
        rows[1]["division"] = "01"
        rows[1]["dimensions"] = "[]"
        self.csv_file("bad.csv", columns, rows)
        self.assertIn("dimensions must be a JSON object", self.run_cli("import-outcomes", path, success=False))
        self.assertEqual(self.run_cli("outcomes"), [])
        for dimensions in ('{"value":NaN}', '{"value":1e999}'):
            rows[1]["dimensions"] = dimensions
            self.csv_file("bad.csv", columns, rows)
            self.assertIn("dimensions must contain finite numbers",
                          self.run_cli("import-outcomes", path, success=False))
            self.assertEqual(self.run_cli("outcomes"), [])

    def test_graph_node_lookup_and_provenance(self):
        columns = ["subject", "predicate", "object", "source"]
        rows = [
            dict(subject="fractions", predicate="prerequisite", object="algebra", source="A"),
            dict(subject="fractions", predicate="prerequisite", object="algebra", source="B"),
            dict(subject="algebra", predicate="related", object="geometry", source="A"),
            dict(subject="reading", predicate="related", object="writing", source="A"),
        ]
        path = self.csv_file("edges.csv", columns, rows)
        self.run_cli("import-edges", path)
        self.run_cli("import-edges", path)
        self.assertEqual(len(self.run_cli("edges")), 4)
        self.assertEqual(len(self.run_cli("edges", "--node", "algebra")), 3)
        self.assertEqual(self.run_cli("edges", "--node", "missing"), [])

    def test_rejects_unexpected_columns(self):
        path = self.csv_file("bad.csv", ["subject", "predicate", "object", "source", "extra"], [])
        self.assertIn("unknown ['extra']", self.run_cli("import-edges", path, success=False))


if __name__ == "__main__":
    unittest.main()
