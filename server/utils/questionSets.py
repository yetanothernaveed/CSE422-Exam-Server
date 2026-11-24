"""Question sets: one directory under questions/<exam_id> is one set."""

import os
import re
import zlib

QUESTION_EXTENSIONS = {".md", ".py", ".java", ".cpp"}


def _natural_key(value):
    """Sort 'A', 'B', 'SET2', 'SET10' in a human-friendly order."""
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part.lower())
        for part in re.split(r"(\d+)", str(value))
    )


def list_sets(questions_folder):
    """Return the set names in an exam's question folder, sorted naturally."""
    if not questions_folder or not os.path.isdir(questions_folder):
        return []
    return sorted(
        (
            name
            for name in os.listdir(questions_folder)
            if not name.startswith("~")
            and os.path.isdir(os.path.join(questions_folder, name))
        ),
        key=_natural_key,
    )


def assign_set(hostname, set_names):
    """Assign a set so consecutive host numbers get consecutive sets.

    'examkiosk1' -> sets[0], 'examkiosk2' -> sets[1], 'examkiosk3' -> sets[0]
    when there are two sets. Hostnames without a trailing number get a stable
    hash-based assignment instead of failing.
    """
    set_names = list(set_names)
    if not set_names:
        return None
    if len(set_names) == 1:
        return set_names[0]

    match = re.search(r"(\d+)\s*$", str(hostname or ""))
    if match:
        index = (max(1, int(match.group(1))) - 1) % len(set_names)
    else:
        index = zlib.crc32(str(hostname or "").encode("utf-8")) % len(set_names)
    return set_names[index]


def get_questions(questions_folder, set_name=None):
    """List question files, using each file's stem as the question ID."""
    questions = []
    set_names = [set_name] if set_name else list_sets(questions_folder)

    for name in set_names:
        set_path = os.path.join(questions_folder, name)
        if not os.path.isdir(set_path):
            continue

        for file_name in sorted(os.listdir(set_path)):
            if file_name.startswith("~"):
                continue
            extension = os.path.splitext(file_name)[1].lower()
            if extension not in QUESTION_EXTENSIONS:
                continue

            stem = os.path.splitext(file_name)[0]
            qid = re.sub(r"[^A-Za-z0-9_-]", "_", stem)
            questions.append(
                {
                    "qid": qid,
                    "set": name,
                    "path": os.path.join(set_path, file_name),
                    "extension": extension,
                }
            )

    return questions


def read_questions(questions_folder, set_name=None):
    """Return question contents in the shape jmxd expects."""
    result = []
    for question in get_questions(questions_folder, set_name):
        with open(question["path"], "r", encoding="utf-8", errors="replace") as file:
            result.append(
                {
                    "qid": question["qid"],
                    "content": file.read(),
                    "extension": question["extension"],
                    "set": question["set"],
                }
            )
    return result
