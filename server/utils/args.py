from pathlib import Path

from db.roster import load_roster

from .enums import SemesterEnum
from .findCurrentSlot import currentSlot


def _ask(prompt, validate, error):
    """Prompt until `validate` returns a value other than None."""
    while True:
        value = input(prompt).strip()
        result = validate(value)
        if result is not None:
            return result
        print(error)


def _confirm(prompt):
    return input(f"{prompt} (y/n): ").strip().lower() == "y"


def _expanded_path(value):
    return str(Path(value).expanduser())


def _roster_csv_path(value):
    """Validate the student list CSV and return its expanded absolute path."""
    if not value:
        return None
    try:
        candidate = Path(value.strip().strip("\"'")).expanduser()
        if not candidate.is_file():
            return None
        load_roster(candidate)
        return str(candidate.resolve())
    except (OSError, UnicodeError, ValueError):
        return None


def take_args():
    course = _ask(
        "Enter the course code: ",
        lambda value: value.lower() if value else None,
        "Course code is required.",
    )
    print()

    semester = _ask(
        "Enter the semester (fall, spring, summer): ",
        lambda value: value.lower()
        if value.lower() in [item.value for item in SemesterEnum]
        else None,
        "Invalid semester. Please enter fall, spring, or summer.",
    )
    print()

    year = _ask(
        "Enter the year (e.g., 2026): ",
        lambda value: value if len(value) == 4 and value.isdigit() else None,
        "Invalid year. Please enter the full four digit year.",
    )
    print()

    section = _ask(
        "Enter the section: ",
        lambda value: int(value) if value.isdigit() and int(value) > 0 else None,
        "Invalid section. Please enter a positive integer.",
    )
    print()

    roster_csv = _ask(
        "Enter the path to the student list CSV (e.g., ~/CSE422L-15.csv): ",
        _roster_csv_path,
        "Invalid CSV path. Please enter a readable student list CSV with ID and Name columns.",
    )
    print()

    quiz_number = _ask(
        "Enter the quiz number [0-infinity]: ",
        lambda value: value if value.isdigit() else None,
        "Invalid quiz number. Please enter a non-negative integer.",
    )
    print()

    slot = currentSlot()
    print(f"Current Slot: {slot}")
    if not _confirm("Confirm the slot ID is correct"):
        slot = _ask(
            "Enter the correct slot ID (e.g., 'SPECIAL', 'MON_8', 'TUE_11'): ",
            lambda value: value if value else None,
            "Slot ID is required.",
        )
    print()

    questions_folder_root = _expanded_path("~/questions")
    print(f"Question folder root path: {questions_folder_root}")
    if not _confirm("Confirm the question folder path is correct"):
        questions_folder_root = _expanded_path(
            _ask(
                "Enter the correct questions folder path: ",
                lambda value: value if value else None,
                "A questions folder path is required.",
            )
        )
    print()

    responses_folder_root = _expanded_path("~/responses")
    print(f"Quiz responses folder root path: {responses_folder_root}")
    if not _confirm("Confirm the quiz responses folder path is correct"):
        responses_folder_root = _expanded_path(
            _ask(
                "Enter the correct responses folder path: ",
                lambda value: value if value else None,
                "A responses folder path is required.",
            )
        )
    print()

    total_time = _ask(
        "Enter the total time for the quiz in minutes: ",
        lambda value: int(value) if value.isdigit() and int(value) > 0 else None,
        "Invalid time. Please enter a positive number of minutes.",
    )
    print()

    return {
        "course": course,
        "semester": semester,
        "section": section,
        "year": year,
        "roster_csv": roster_csv,
        "quiz_number": quiz_number,
        "slot": slot,
        "questions_folder_root": questions_folder_root,
        "responses_folder_root": responses_folder_root,
        "total_time": total_time,
    }
