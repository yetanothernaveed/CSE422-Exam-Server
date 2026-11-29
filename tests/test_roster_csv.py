"""Roster CSV parsing and the startup prompt that selects the CSV."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SERVER_DIR = ROOT / "server"
sys.path.insert(0, str(SERVER_DIR))

from db import createAndPopulate
from db.roster import RosterError, load_roster
from utils import args


class RecordingCursor:
    def __init__(self, statements):
        self.statements = statements

    def execute(self, statement, params=None):
        self.statements.append((statement, params))

    def close(self):
        pass


class RecordingConnection:
    def __init__(self):
        self.statements = []
        self.committed = False

    def cursor(self):
        return RecordingCursor(self.statements)

    def commit(self):
        self.committed = True


class RosterCsvTests(unittest.TestCase):
    def test_section_export_is_parsed(self):
        roster = load_roster(ROOT / "CSE422L-15.csv")

        self.assertEqual(len(roster), 36)
        self.assertEqual(roster["18101280"], "Muntasir Mahmud Niloy")
        self.assertEqual(roster["24301504"], "Sadia Rahman")
        self.assertEqual(
            roster["24301182"], "Fariha Farbeen Ahmed (shifted from sec 08)"
        )
        for student_id, student_name in roster.items():
            self.assertEqual(student_id, student_id.strip())
            self.assertEqual(student_name, student_name.strip())

    def test_ignores_extra_columns_secondary_header_and_blank_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "roster.csv"
            path.write_text(
                "SL,ID,Name,GSUITE,,Lab 1\n"
                ",,,,,12 / 10\n"
                "1,111,A Student,a@example.com,,1.25\n"
                "\n"
                "2,222,B Student,b@example.com,,2\n"
                "2,222,B Student,b@example.com,,3\n",
                encoding="utf-8",
            )

            self.assertEqual(
                load_roster(path), {"111": "A Student", "222": "B Student"}
            )

    def test_handles_bom_and_surrounding_whitespace(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "roster.csv"
            path.write_text("\ufeffID,Name\n 111 , A Student \n", encoding="utf-8")

            self.assertEqual(load_roster(path), {"111": "A Student"})

    def test_rejects_missing_columns_rows_and_files(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)

            no_columns = base / "no_columns.csv"
            no_columns.write_text("SL,Roll,Lab\n1,111,1.25\n", encoding="utf-8")
            with self.assertRaisesRegex(RosterError, "ID.*Name"):
                load_roster(no_columns)

            empty = base / "empty.csv"
            empty.write_text("ID,Name\n,\n\n", encoding="utf-8")
            with self.assertRaisesRegex(RosterError, "No students"):
                load_roster(empty)

            conflict = base / "conflict.csv"
            conflict.write_text("ID,Name\n111,A Student\n111,Other Name\n", encoding="utf-8")
            with self.assertRaisesRegex(RosterError, "Conflicting rows"):
                load_roster(conflict)

            with self.assertRaisesRegex(RosterError, "not found"):
                load_roster(base / "missing.csv")

    def test_populate_students_inserts_csv_roster(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "roster.csv"
            path.write_text("ID,Name\n111,A Student\n222,B Student\n", encoding="utf-8")
            connection = RecordingConnection()

            createAndPopulate.populate_students(connection, path, "exam_db")

            self.assertEqual(connection.statements[0], ("USE exam_db", None))
            inserts = [
                params
                for statement, params in connection.statements
                if statement.startswith("INSERT INTO students")
            ]
            self.assertEqual(inserts, [("111", "A Student"), ("222", "B Student")])
            self.assertTrue(connection.committed)

    def test_startup_flow_prompts_for_csv_path(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "roster.csv"
            path.write_text("ID,Name\n111,A Student\n", encoding="utf-8")
            answers = iter(
                [
                    "cse422l",
                    "fall",
                    "2026",
                    "15",
                    str(Path(temp) / "missing.csv"),
                    f'"{path}"',
                    "1",
                    "y",
                    "y",
                    "y",
                    "60",
                ]
            )

            with mock.patch("builtins.input", lambda prompt="": next(answers)):
                with mock.patch.object(args, "currentSlot", return_value="SPECIAL"):
                    parsed = args.take_args()

            self.assertEqual(parsed["roster_csv"], str(path.resolve()))
            self.assertEqual(parsed["section"], 15)


if __name__ == "__main__":
    unittest.main()
