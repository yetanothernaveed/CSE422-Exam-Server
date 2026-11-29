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
from utils import folderStructure, questionSets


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
        elif "create table if not exists host_sets" in sql:
            self._rows = []
        elif "replace into host_sets" in sql:
            client_ip, hostname, set_name = params
            self.store["host_sets"][client_ip] = (
                client_ip,
                hostname,
                set_name,
                datetime.now(),
            )
            self._rows = []
        elif "from host_sets where client_ip" in sql:
            row = self.store["host_sets"].get(params[0])
            self._rows = [(row[2],)] if row else []
        elif "from host_sets where hostname" in sql:
            self._rows = [
                (row[2],)
                for row in self.store["host_sets"].values()
                if row[1] == params[0]
            ]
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
            "host_sets": {},
        }

    def get_connection(self):
        return FakeConnection(self.store)


class RouterContractTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        base = Path(self.temp_dir.name)
        self.exam_id = "cse422l_test"

        exam_folder = base / "questions" / self.exam_id
        for set_name, filename in (("A", "genetic_algorithm.py"), ("B", "a_star.py")):
            # Mirror the example setup: <exam_id>/<set>/Q1/<question file>.
            question_folder = exam_folder / set_name / "Q1"
            question_folder.mkdir(parents=True)
            (question_folder / filename).write_text(
                f"# question from set {set_name}\n", encoding="utf-8"
            )

        responses_folder = base / "responses" / self.exam_id
        responses_folder.mkdir(parents=True)

        self.user_args = {
            "exam_id": self.exam_id,
            "questions_folder": exam_folder,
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

    def call(self, action, payload=None, client_addr=None):
        return router.router(
            {"action": action, "payload": payload if payload is not None else {}},
            self.user_args,
            self.pool,
            client_addr=client_addr,
        )

    def test_neighboring_hosts_get_alternating_sets(self):
        sets = questionSets.list_sets(self.user_args["questions_folder"])
        self.assertEqual(sets, ["A", "B"])
        self.assertEqual(questionSets.assign_set("examkiosk1", sets), "A")
        self.assertEqual(questionSets.assign_set("examkiosk2", sets), "B")
        self.assertEqual(questionSets.assign_set("examkiosk3", sets), "A")

        three_sets = ["A", "B", "C"]
        self.assertEqual(
            [questionSets.assign_set(f"pc{number}", three_sets) for number in range(1, 5)],
            ["A", "B", "C", "A"],
        )
        self.assertEqual(
            questionSets.assign_set("kiosk-without-number", sets),
            questionSets.assign_set("kiosk-without-number", sets),
        )

    def test_question_discovery_supports_nested_and_flat_sets(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)

            nested = base / "nested_exam"
            question_folder = nested / "A" / "Q1"
            question_folder.mkdir(parents=True)
            (question_folder / "genetic_algorithm.py").write_text(
                "nested code\n", encoding="utf-8"
            )
            (nested / "A" / "~backup.py").write_text("ignore me\n", encoding="utf-8")

            folderStructure.validate_questions_folder(base, "nested_exam")
            self.assertEqual(
                [question["qid"] for question in questionSets.get_questions(nested, "A")],
                ["Q1"],
            )
            self.assertEqual(
                questionSets.read_questions(nested, "A")[0]["content"], "nested code\n"
            )

            flat = base / "flat_exam"
            (flat / "A").mkdir(parents=True)
            (flat / "A" / "genetic_algorithm.py").write_text("flat code\n", encoding="utf-8")

            folderStructure.validate_questions_folder(base, "flat_exam")
            self.assertEqual(
                [question["qid"] for question in questionSets.get_questions(flat, "A")],
                ["genetic_algorithm"],
            )

    def test_stats_with_no_submissions_is_success(self):
        response = self.call("get_stats", {"student_id": "S1"})
        self.assertEqual(response["status"], "SUCCESS")
        stats = response["payload"]["stats"]
        self.assertIsInstance(stats, str)
        self.assertIn("no submissions", stats.lower())
        self.assertIn("graded", stats.lower())
        self.assertIn("no scores", stats.lower())

    def test_every_cli_action_is_handled(self):
        hello = self.call("hello")
        self.assertEqual(hello["status"], "SUCCESS")
        self.assertIn("graded", hello["message"].lower())
        self.assertIn("no scores", hello["message"].lower())

        start = self.call(
            "start",
            {"student_id": "S1", "hostname": "examkiosk1"},
            client_addr=("10.0.0.1", 40001),
        )
        self.assertEqual(start["status"], "SUCCESS")
        for key in ("student_id", "student_name", "exam_id", "questions", "notice"):
            self.assertIn(key, start["payload"])
        self.assertEqual(start["payload"]["set"], "A")
        self.assertEqual(start["payload"]["total_sets"], 2)
        self.assertEqual(
            [question["qid"] for question in start["payload"]["questions"]], ["Q1"]
        )
        self.assertEqual(
            start["payload"]["questions"][0]["content"], "# question from set A\n"
        )
        self.assertIn("ungraded", start["payload"]["notice"].lower())
        responses_root = Path(self.user_args["responses_folder"])
        self.assertTrue((responses_root / "A" / "S1").is_dir())

        kiosk2 = self.call(
            "start",
            {"student_id": "S1", "hostname": "examkiosk2"},
            client_addr=("10.0.0.2", 40002),
        )
        self.assertEqual(kiosk2["payload"]["set"], "B")
        self.assertEqual(
            [question["qid"] for question in kiosk2["payload"]["questions"]], ["Q1"]
        )
        self.assertEqual(
            kiosk2["payload"]["questions"][0]["content"], "# question from set B\n"
        )
        self.assertTrue((responses_root / "B" / "S1").is_dir())

        kiosk3 = self.call(
            "start",
            {"student_id": "S1", "hostname": "examkiosk3"},
            client_addr=("10.0.0.3", 40003),
        )
        self.assertEqual(kiosk3["payload"]["set"], "A")

        end = self.call("end", {"student_id": "S1"})
        self.assertEqual(end["status"], "SUCCESS")

        questions = self.call("get_questions", client_addr=("10.0.0.2", 40002))
        self.assertEqual(questions["status"], "SUCCESS")
        self.assertEqual(questions["payload"]["set"], "B")
        self.assertEqual(questions["payload"]["questions"][0]["qid"], "Q1")
        self.assertEqual(
            questions["payload"]["questions"][0]["content"], "# question from set B\n"
        )
        self.assertIn("set b", questions["message"].lower())

        questions_again = self.call("get_questions", client_addr=("10.0.0.1", 40001))
        self.assertEqual(questions_again["payload"]["set"], "A")
        self.assertEqual(questions_again["payload"]["questions"][0]["qid"], "Q1")

        code = "print('hello')\n"
        submission = self.call(
            "submit",
            {
                "student_id": "S1",
                "pc_id": "examkiosk1",
                "qid": "Q1",
                "filename": "Q1.py",
                "code": code,
            },
            client_addr=("10.0.0.1", 40001),
        )
        self.assertEqual(submission["status"], "SUCCESS")
        details = submission["payload"]
        self.assertEqual(details["verdict"], "UNGRADED")
        self.assertEqual(details["score"], 0)
        self.assertIsInstance(details["score"], int)
        self.assertIn("graded", details["details"].lower())
        self.assertIn("no verdict or score", details["details"].lower())
        self.assertEqual(len(self.pool.store["submissions"]), 1)

        student_folder = Path(self.user_args["responses_folder"]) / "A" / "S1"
        saved_files = list(student_folder.glob("Q1_*.py"))
        self.assertEqual(len(saved_files), 1)
        self.assertNotIn("scored", saved_files[0].name)
        self.assertEqual(saved_files[0].read_text(encoding="utf-8"), code)

        stats = self.call("get_stats", {"student_id": "S1"})
        self.assertEqual(stats["status"], "SUCCESS")
        self.assertIn("Q1", stats["payload"]["stats"])
        self.assertNotIn("Best Score", stats["payload"]["stats"])
        self.assertIn("graded", stats["payload"]["stats"].lower())
        self.assertIn("no scores", stats["payload"]["stats"].lower())

        for action in ("get_recent_submissions", "get_best_submission"):
            response = self.call(
                action,
                {"student_id": "S1", "qid": "Q1"},
                client_addr=("10.0.0.1", 40001),
            )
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

    def test_submissions_are_grouped_by_set(self):
        for hostname, ip in (("examkiosk1", "10.0.0.1"), ("examkiosk2", "10.0.0.2")):
            response = self.call(
                "start",
                {"student_id": "S1", "hostname": hostname},
                client_addr=(ip, 40000),
            )
            self.assertEqual(response["status"], "SUCCESS")

        responses_root = Path(self.user_args["responses_folder"])
        for set_name, ip, hostname, code in (
            ("A", "10.0.0.1", "examkiosk1", "set A code\n"),
            ("B", "10.0.0.2", "examkiosk2", "set B code\n"),
        ):
            response = self.call(
                "submit",
                {
                    "student_id": "S1",
                    "pc_id": hostname,
                    "qid": "Q1",
                    "filename": "Q1.py",
                    "code": code,
                },
                client_addr=(ip, 40000),
            )
            self.assertEqual(response["status"], "SUCCESS")

            files = list((responses_root / set_name / "S1").glob("Q1_*.py"))
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0].read_text(encoding="utf-8"), code)

            fetched = self.call(
                "get_best_submission",
                {"student_id": "S1", "qid": "Q1"},
                client_addr=(ip, 40000),
            )
            self.assertEqual(fetched["status"], "SUCCESS")
            self.assertEqual(fetched["payload"]["submissions"][0]["content"], code)
            self.assertIn(f"set {set_name.lower()}", fetched["message"].lower())

        # A new IP but a known hostname still resolves to that PC's set.
        by_hostname = self.call(
            "submit",
            {
                "student_id": "S1",
                "pc_id": "examkiosk2",
                "qid": "Q1",
                "filename": "Q1.py",
                "code": "hostname fallback\n",
            },
            client_addr=("10.9.9.9", 40000),
        )
        self.assertEqual(by_hostname["status"], "SUCCESS")
        self.assertEqual(len(list((responses_root / "B" / "S1").glob("Q1_*.py"))), 2)

        # With no mapping at all, the submission is still saved in the exam root.
        unmapped = self.call(
            "submit",
            {
                "student_id": "S1",
                "pc_id": "unknown-pc",
                "qid": "Q1",
                "filename": "Q1.py",
                "code": "no mapping\n",
            },
            client_addr=("10.9.9.8", 40000),
        )
        self.assertEqual(unmapped["status"], "SUCCESS")
        self.assertEqual(len(list((responses_root / "S1").glob("Q1_*.py"))), 1)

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
