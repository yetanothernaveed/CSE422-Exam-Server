import os

QUESTION_EXTENSIONS = {".md", ".py", ".java", ".cpp"}


def get_questions(questions_folder):
    """List question files one level below the exam's question folder."""
    questions = []
    for root, dirs, _ in os.walk(questions_folder):
        for dir_name in dirs:
            if dir_name.startswith("~"):
                continue

            dir_path = os.path.join(root, dir_name)
            for file_name in os.listdir(dir_path):
                if file_name.startswith("~"):
                    continue
                extension = os.path.splitext(file_name)[1].lower()
                if extension in QUESTION_EXTENSIONS:
                    questions.append(
                        {
                            "qid": dir_name,
                            "path": os.path.join(dir_path, file_name),
                            "extension": extension,
                        }
                    )
    return questions


def get_questions_controller(payload, user_args):
    if not user_args or not isinstance(user_args, dict):
        raise ValueError("Get Questions Controller: User arguments must be provided")

    questions_folder = user_args.get("questions_folder")
    if not questions_folder:
        raise ValueError(
            "Get Questions Controller: 'questions_folder' must be provided in user arguments"
        )

    questions_payload = []
    for question in get_questions(questions_folder):
        with open(question["path"], "r", encoding="utf-8", errors="replace") as file:
            questions_payload.append(
                {
                    "qid": question["qid"],
                    "content": file.read(),
                    "extension": question["extension"],
                }
            )

    return {
        "status": "SUCCESS",
        "message": "Questions retrieved successfully. This exam is ungraded.",
        "payload": {"questions": questions_payload},
    }
