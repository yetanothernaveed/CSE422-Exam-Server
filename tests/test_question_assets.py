"""Question payload checks for PDF assets and writable_ filenames."""

import base64
import sys
import tempfile
import unittest
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1] / "server"
sys.path.insert(0, str(SERVER_DIR))

from controller.getQuestionsController import get_questions_controller
from utils import folderStructure, questionSets


class QuestionAssetTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base = Path(self.temp_dir.name)
        self.questions_root = self.base / "questions"
        self.exam = self.questions_root / "exam"
        self.question_folder = self.exam / "A" / "Q1"
        self.question_folder.mkdir(parents=True)
        self.user_args = {
            "questions_folder": self.exam,
            "responses_folder": self.base / "responses",
        }

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_pdf_and_writable_filename_reach_remote_payload(self):
        pdf_bytes = b"%PDF-1.4\n\x00\xff\x00\n%%EOF\n"
        (self.question_folder / "problem.pdf").write_bytes(pdf_bytes)
        (self.question_folder / "writable_starter.py").write_text(
            "answer = 42\n", encoding="utf-8"
        )

        folderStructure.validate_questions_folder(self.questions_root, "exam")

        response = get_questions_controller({"set": "A"}, self.user_args)
        self.assertEqual(response["status"], "SUCCESS")
        questions = {
            item["filename"]: item for item in response["payload"]["questions"]
        }
        self.assertEqual(set(questions), {"problem.pdf", "writable_starter.py"})

        pdf = questions["problem.pdf"]
        self.assertEqual(pdf["qid"], "Q1")
        self.assertEqual(pdf["extension"], ".pdf")
        self.assertEqual(pdf["encoding"], "base64")
        self.assertEqual(pdf["mime_type"], "application/pdf")
        self.assertEqual(pdf["size"], len(pdf_bytes))
        self.assertEqual(base64.b64decode(pdf["content"]), pdf_bytes)

        starter = questions["writable_starter.py"]
        self.assertEqual(starter["qid"], "Q1")
        self.assertEqual(starter["encoding"], "text")
        self.assertEqual(starter["content"], "answer = 42\n")
        self.assertEqual(starter["size"], len(b"answer = 42\n"))

    def test_writable_pdf_keeps_prefix_in_payload(self):
        pdf_bytes = b"%PDF-1.4\n%%EOF\n"
        (self.question_folder / "writable_handout.pdf").write_bytes(pdf_bytes)

        questions = questionSets.read_questions(self.exam, "A")
        self.assertEqual(len(questions), 1)
        self.assertEqual(questions[0]["filename"], "writable_handout.pdf")
        self.assertEqual(questions[0]["encoding"], "base64")
        self.assertEqual(base64.b64decode(questions[0]["content"]), pdf_bytes)

    def test_flat_pdf_uses_filename_stem_as_question_id(self):
        flat = self.exam / "B"
        flat.mkdir(parents=True)
        (flat / "handout.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")

        questions = questionSets.read_questions(self.exam, "B")
        self.assertEqual(len(questions), 1)
        self.assertEqual(questions[0]["qid"], "handout")
        self.assertEqual(questions[0]["filename"], "handout.pdf")
        self.assertEqual(questions[0]["encoding"], "base64")

    def test_duplicate_destination_is_rejected(self):
        (self.question_folder / "starter.py").write_text("one\n", encoding="utf-8")
        (self.question_folder / "writable_starter.py").write_text(
            "two\n", encoding="utf-8"
        )

        with self.assertRaisesRegex(ValueError, "Duplicate question file"):
            questionSets.read_questions(self.exam, "A")


if __name__ == "__main__":
    unittest.main()
