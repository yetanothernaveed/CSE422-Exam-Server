"""Student roster loaded from a CSV file given at server startup."""

import csv
from pathlib import Path

ID_COLUMNS = ("id", "student id", "student_id", "studentid")
NAME_COLUMNS = ("name", "student name", "student_name", "studentname")
HEADER_SCAN_LIMIT = 10


class RosterError(ValueError):
    """Raised when a roster CSV cannot be read or has no usable students."""


def _find_columns(rows):
    """Return (header index, ID column, Name column) from the first header row."""
    for row_number, row in enumerate(rows[:HEADER_SCAN_LIMIT]):
        normalized = [cell.strip().lower() for cell in row]
        id_column = next((i for i, cell in enumerate(normalized) if cell in ID_COLUMNS), None)
        name_column = next(
            (i for i, cell in enumerate(normalized) if cell in NAME_COLUMNS), None
        )
        if id_column is not None and name_column is not None:
            return row_number, id_column, name_column
    raise RosterError("CSV must have an 'ID' column and a 'Name' column.")


def load_roster(path):
    """Read a {student_id: student_name} roster from `path`.

    The section exports have a second header row of dates/lab names, blank
    separator rows, and attendance/performance columns. Only the ID and Name
    columns are used; any other column is ignored.
    """
    csv_path = Path(path).expanduser()
    if not csv_path.is_file():
        raise RosterError(f"Student list CSV not found: {csv_path}")

    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
    except (OSError, UnicodeError, csv.Error) as e:
        raise RosterError(f"Could not read student list CSV '{csv_path}': {e}") from e

    header_index, id_column, name_column = _find_columns(rows)
    roster = {}
    for row in rows[header_index + 1 :]:
        if id_column >= len(row) or name_column >= len(row):
            continue
        student_id = row[id_column].strip()
        student_name = row[name_column].strip()
        if not student_id or not student_name:
            continue
        if student_id.lower() in ID_COLUMNS and student_name.lower() in NAME_COLUMNS:
            continue
        if student_id in roster and roster[student_id] != student_name:
            raise RosterError(
                f"Conflicting rows for student ID {student_id}: "
                f"'{roster[student_id]}' and '{student_name}'."
            )
        roster[student_id] = student_name

    if not roster:
        raise RosterError(f"No students found in student list CSV: {csv_path}")
    return roster
