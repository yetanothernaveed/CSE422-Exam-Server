from pathlib import Path

# Kept in sync with getQuestionsController. No judge/testcase folders needed.
QUESTION_EXTENSIONS = {".md", ".py", ".java", ".cpp"}


def validate_questions_folder(questions_folder_root, exam_id):
    """Check that the exam's question folder contains deliverable questions."""
    questions_root = Path(questions_folder_root).expanduser()
    exam_folder = questions_root / str(exam_id)

    if not exam_folder.is_dir():
        raise FileNotFoundError(f"Questions folder with exam ID does not exist: {exam_folder}")

    subfolders = sorted(
        folder
        for folder in exam_folder.iterdir()
        if folder.is_dir() and not folder.name.startswith("~")
    )
    if not subfolders:
        raise FileNotFoundError(f"No question folders found inside: {exam_folder}")

    print(f"Found {len(subfolders)} question folder(s) inside '{exam_folder}':")
    for folder in subfolders:
        print(f" - {folder.name}")

        question_files = [
            item
            for item in folder.iterdir()
            if item.is_file()
            and not item.name.startswith("~")
            and item.suffix.lower() in QUESTION_EXTENSIONS
        ]
        if not question_files:
            raise FileNotFoundError(
                f"Question folder '{folder.name}' has no {', '.join(sorted(QUESTION_EXTENSIONS))} file."
            )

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
