"""Regression test: schema.sql must work with the C-extension MySQL cursor."""

import sys
import unittest
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1] / "server"
sys.path.insert(0, str(SERVER_DIR))

from db import createAndPopulate


class RecordingCursor:
    def __init__(self):
        self.statements = []

    def execute(self, statement, **kwargs):
        if kwargs:
            raise AssertionError(f"multi=True is not supported by CMySQLCursor: {kwargs}")
        self.statements.append(statement)

    def close(self):
        pass


class RecordingConnection:
    def __init__(self):
        self.cursor_obj = RecordingCursor()

    def cursor(self):
        return self.cursor_obj


class SchemaSetupTests(unittest.TestCase):
    def test_apply_schema_executes_each_statement_separately(self):
        connection = RecordingConnection()

        createAndPopulate.apply_schema(connection, "cse422l_test")

        statements = connection.cursor_obj.statements
        self.assertEqual(len(statements), 6)
        self.assertIn("CREATE DATABASE IF NOT EXISTS cse422l_test", statements[0])
        self.assertEqual(statements[1], "USE cse422l_test")
        self.assertIn("CREATE TABLE students", statements[2])
        self.assertIn("CREATE TABLE sessions", statements[3])
        self.assertIn("CREATE TABLE submissions", statements[4])
        self.assertIn("CREATE TABLE host_sets", statements[5])

        self.assertFalse(any("__DB_NAME__" in statement for statement in statements))
        self.assertFalse(
            any(statement.lstrip().startswith("--") for statement in statements)
        )


if __name__ == "__main__":
    unittest.main()
