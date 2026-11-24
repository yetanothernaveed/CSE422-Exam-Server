from pathlib import Path

from . import questionSets

# Kept in sync with the question loader. No judge/testcase folders needed.
QUESTION_EXTENSIONS = questionSets.QUESTION_EXTENSIONS


def validate_questions_folder(questions_folder_root, exam_id):
    """Check that every set contains at least one deliverable question."""
    questions_root = Path(questions_folder_root).expanduser()
    exam_folder = questions_root / str(exam_id)

    if not exam_folder.is_dir():
        raise FileNotFoundError(f"Questions folder with exam ID does not exist: {exam_folder}")

    sets = questionSets.list_sets(exam_folder)
    if not sets:
        raise FileNotFoundError(f"No question sets found inside: {exam_folder}")

    print(f"Found {len(sets)} question set(s) inside '{exam_folder}':")
    for set_name in sets:
        questions = questionSets.get_questions(exam_folder, set_name)
        if not questions:
            raise FileNotFoundError(
                f"Question set '{set_name}' has no "
                f"{', '.join(sorted(QUESTION_EXTENSIONS))} file in a question folder."
            )

        qids = ", ".join(question["qid"] for question in questions)
        print(f" - {set_name}: {len(questions)} question(s) [{qids}]")

    return exam_folder


def validate_responses_folder(responses_folder_root, exam_id):
    """Create (or reuse) the response folder for this exam."""
    responses_root = Path(responses_folder_root).expanduser()
    exam_folder = responses_root / str(exam_id)

    if exam_folder.is_dir():
        print(f"Response folder with exam ID already exists at: {exam_folder}. Moving on.")
    else:
        exam_folder.mkdir(parents=True, exist_ok=True)
        print(f"Response folder did not exist, so it was created at: {exam_folder}")

    return exam_folder


def validate(questions_folder_root, responses_folder_root, exam_id):
    """Return (validated_questions_path, validated_responses_path)."""
    print("--- Validating Questions Folder ---")
    questions_path = validate_questions_folder(questions_folder_root, exam_id)

    print("\n--- Validating Responses Folder ---")
    responses_path = validate_responses_folder(responses_folder_root, exam_id)

    print("\nFolder Validations Complete.")
    return questions_path, responses_path
