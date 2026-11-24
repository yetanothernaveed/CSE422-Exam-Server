"""Contract checks for every action jmxd can send to this server."""

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1] / "server"
sys.path.insert(0, str(SERVER_DIR))

import router
from controller import startController
from db import connectToDB


class FakeCursor:
    def __init__(self, store, dictionary=False):
        self.store = store
        self.dictionary = dictionary
        self._rows = []

    def execute(self, query, params=None):
        sql = " ".join(query.split()).lower()

        if "select 1 from students where id = %s" in sql:
            self._rows = [(1,)] if params[0] in self.store["students"] else []
        elif "from students where id = %s" in sql:
            self._rows = [(params[0], "Test Student")] if params[0] in self.store["students"] else []
        elif "from sessions where hostname" in sql:
            self._rows = sorted(
                [
                    (student_id, when)
                    for hostname, student_id, when in self.store["sessions"]
                    if hostname == params[0]
                ],
                key=lambda row: (row[1], row[0]),
                reverse=True,
            )
        elif "replace into sessions" in sql:
            hostname, student_id = params
            self.store["sessions"] = [
                entry
                for entry in self.store["sessions"]
                if not (entry[0] == hostname and entry[1] == student_id)
            ]
            self.store["sessions"].append((hostname, student_id, datetime.now()))
            self._rows = []
        elif "insert into submissions" in sql:
            self.store["submissions"].append((params[0], params[1], params[2], datetime.now()))
            self._rows = []
        elif "from submissions where student_id" in sql and "count(*)" in sql:
            counts = {}
            last_times = {}
            for student_id, _pc_id, qid, when in self.store["submissions"]:
                if student_id != params[0]:
                    continue
                counts[qid] = counts.get(qid, 0) + 1
                last_times[qid] = max(last_times.get(qid, when), when)

            if self.dictionary:
                self._rows = [
                    {
                        "question_id": qid,
                        "total_submissions": count,
                        "last_submission": last_times[qid],
                    }
                    for qid, count in sorted(counts.items())
                ]
            else:
                self._rows = [
                    (qid, count, last_times[qid]) for qid, count in sorted(counts.items())
                ]
        else:
            raise AssertionError(f"Unexpected SQL: {query}")

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def close(self):
        pass


class FakeConnection:
    def __init__(self, store):
        self.store = store

    def cursor(self, dictionary=False):
        return FakeCursor(self.store, dictionary=dictionary)

    def close(self):
        pass


class FakePool:
    def __init__(self):
        self.store = {
            "students": {"S1"},
            "sessions": [],
            "submissions": [],
        }

    def get_connection(self):
        return FakeConnection(self.store)


class RouterContractTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        base = Path(self.temp_dir.name)
        self.exam_id = "cse422l_test"

        question_folder = base / "questions" / self.exam_id / "Q1"
        question_folder.mkdir(parents=True)
        (question_folder / "Q1.md").write_text("Question Q1", encoding="utf-8")

        responses_folder = base / "responses" / self.exam_id
        responses_folder.mkdir(parents=True)

        self.user_args = {
            "exam_id": self.exam_id,
            "questions_folder": question_folder.parent,
            "responses_folder": responses_folder,
            "total_time": 60,
        }

        self.pool = FakePool()
        self.original_pool = connectToDB.DB_CONN_POOL
        connectToDB.DB_CONN_POOL = self.pool

        self.original_dialog = startController.request_approval_dialog
        startController.request_approval_dialog = lambda title, message: True

    def tearDown(self):
        connectToDB.DB_CONN_POOL = self.original_pool
        startController.request_approval_dialog = self.original_dialog
        self.temp_dir.cleanup()

    def call(self, action, payload=None):
        return router.router(
            {"action": action, "payload": payload if payload is not None else {}},
            self.user_args,
            self.pool,
        )

    def test_stats_with_no_submissions_is_success(self):
        response = self.call("get_stats", {"student_id": "S1"})
        self.assertEqual(response["status"], "SUCCESS")
        stats = response["payload"]["stats"]
        self.assertIsInstance(stats, str)
        self.assertIn("no submissions", stats.lower())
        self.assertIn("ungraded", stats.lower())

    def test_every_cli_action_is_handled(self):
        hello = self.call("hello")
        self.assertEqual(hello["status"], "SUCCESS")
        self.assertIn("ungraded", hello["message"].lower())

        start = self.call("start", {"student_id": "S1", "hostname": "pc1"})
        self.assertEqual(start["status"], "SUCCESS")
        for key in ("student_id", "student_name", "exam_id", "questions", "notice"):
            self.assertIn(key, start["payload"])
        self.assertEqual(start["payload"]["questions"][0]["qid"], "Q1")
        self.assertIn("ungraded", start["payload"]["notice"].lower())

        end = self.call("end", {"student_id": "S1"})
        self.assertEqual(end["status"], "SUCCESS")

        questions = self.call("get_questions")
        self.assertEqual(questions["status"], "SUCCESS")
        self.assertEqual(questions["payload"]["questions"][0]["extension"], ".md")

        code = "print('hello')\n"
        submission = self.call(
            "submit",
            {
                "student_id": "S1",
                "pc_id": "pc1",
                "qid": "q1",
                "filename": "Q1.py",
                "code": code,
            },
        )
        self.assertEqual(submission["status"], "SUCCESS")
        details = submission["payload"]
        self.assertEqual(details["verdict"], "UNGRADED")
        self.assertEqual(details["score"], 0)
        self.assertIsInstance(details["score"], int)
        self.assertIn("ungraded", details["details"].lower())
        self.assertEqual(len(self.pool.store["submissions"]), 1)

        student_folder = Path(self.user_args["responses_folder"]) / "S1"
        saved_files = list(student_folder.glob("Q1_*.py"))
        self.assertEqual(len(saved_files), 1)
        self.assertNotIn("scored", saved_files[0].name)
        self.assertEqual(saved_files[0].read_text(encoding="utf-8"), code)

        stats = self.call("get_stats", {"student_id": "S1"})
        self.assertEqual(stats["status"], "SUCCESS")
        self.assertIn("Q1", stats["payload"]["stats"])
        self.assertNotIn("Best Score", stats["payload"]["stats"])
        self.assertIn("ungraded", stats["payload"]["stats"].lower())

        for action in ("get_recent_submissions", "get_best_submission"):
            response = self.call(action, {"student_id": "S1", "qid": "Q1"})
            self.assertEqual(response["status"], "SUCCESS")
            self.assertIn("ungraded", response["message"].lower())
            submissions = response["payload"]["submissions"]
            self.assertEqual(len(submissions), 1)
            self.assertEqual(submissions[0]["content"], code)
            self.assertEqual(submissions[0]["extension"], ".py")
            self.assertEqual(Path(submissions[0]["filename"]).name, submissions[0]["filename"])

        fallback = self.call("get")
        self.assertEqual(fallback["status"], "SUCCESS")

        unknown = self.call("not_a_command")
        self.assertEqual(unknown["status"], "ERROR")

    def test_submit_rejects_unsafe_filename(self):
        response = self.call(
            "submit",
            {
                "student_id": "S1",
                "pc_id": "pc1",
                "qid": "Q1",
                "filename": "../evil.py",
                "code": "pass\n",
            },
        )
        self.assertEqual(response["status"], "ERROR")


if __name__ == "__main__":
    unittest.main()
