import os
from datetime import datetime, timezone

from db import hostSets

UNGRADED_DETAILS = (
    "Submission saved. This exam is not auto-graded: CSE422L submissions are never "
    "auto-graded and no verdict or score is computed. The score field is 0 only "
    "because the CLI expects an integer."
)


def _plain_component(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid {label}.")
    value = value.strip()
    if (
        value in (".", "..")
        or os.path.basename(value) != value
        or "/" in value
        or "\\" in value
    ):
        raise ValueError(f"Invalid {label}.")
    return value


def _validate_request(payload, user_args):
    payload = payload if isinstance(payload, dict) else {}
    user_args = user_args if isinstance(user_args, dict) else {}

    qid = _plain_component(payload.get("qid"), "qid")
    filename = _plain_component(payload.get("filename"), "filename")
    extension = os.path.splitext(filename)[1].lower().lstrip(".")
    if not extension:
        raise ValueError("Filename must have an extension.")

    student_id = _plain_component(payload.get("student_id"), "student_id")
    pc_id = payload.get("pc_id") or "unknown"
    pc_id = _plain_component(pc_id, "pc_id")

    code = payload.get("code")
    if not isinstance(code, str):
        raise ValueError("Code must be a string.")

    responses_folder = user_args.get("responses_folder")
    if not isinstance(responses_folder, (str, os.PathLike)) or not os.fspath(
        responses_folder
    ):
        raise ValueError("Missing responses_folder in server arguments.")

    return qid, filename, extension, student_id, pc_id, code, os.fspath(responses_folder)


def _record_submission(pool, student_id, pc_id, qid):
    """Best-effort audit record; the saved file is the source of truth."""
    if pool is None:
        return False

    conn = None
    cursor = None
    try:
        conn = pool.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM students WHERE id = %s", (student_id,))
        if cursor.fetchone() is None:
            print(f"Warning: student {student_id} is not in the roster; file still saved.")
            return False

        cursor.execute(
            "INSERT INTO submissions (student_id, pc_id, question_id) VALUES (%s, %s, %s)",
            (student_id, pc_id, qid),
        )
        return True
    except Exception as e:
        print(f"Warning: could not record submission in the database: {e}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def _client_ip(client_addr):
    if isinstance(client_addr, (tuple, list)) and client_addr:
        return client_addr[0]
    return client_addr if client_addr else None


def submit(payload, user_args, DB_CONN_POOL, client_addr=None):
    """Save a student's solution. No execution, judging, or scoring happens."""
    try:
        qid, filename, extension, student_id, pc_id, code, responses_folder = (
            _validate_request(payload, user_args)
        )
    except ValueError as e:
        return {"status": "ERROR", "message": str(e)}

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    safe_pc = pc_id.replace(".", "_")
    saved_filename = f"{qid}_{stamp}_{safe_pc}.{extension}"

    selected_set = hostSets.resolve_set(
        DB_CONN_POOL, client_ip=_client_ip(client_addr), hostname=pc_id
    )
    if selected_set:
        responses_folder = os.path.join(responses_folder, selected_set)
    else:
        # Never discard a submission just because the host mapping is missing.
        print(
            f"Warning: no question set is recorded for PC {pc_id}; "
            f"saving {student_id}'s submission in the exam root folder."
        )

    student_folder = os.path.join(responses_folder, student_id)
    os.makedirs(student_folder, exist_ok=True)
    saved_path = os.path.join(student_folder, saved_filename)

    try:
        with open(saved_path, "w", encoding="utf-8", newline="") as file:
            file.write(code)
    except OSError as e:
        return {
            "status": "ERROR",
            "message": f"Could not save submission: {e}",
        }

    print(f"Ungraded submission for {student_id} on {qid} written to {saved_path}")
    _record_submission(DB_CONN_POOL, student_id, pc_id, qid)

    return {
        "status": "SUCCESS",
        "message": f"Submission for {qid} saved (ungraded).",
        "payload": {
            "verdict": "UNGRADED",
            "score": 0,
            "details": f"{UNGRADED_DETAILS} Saved as {saved_filename}.",
            "filename": saved_filename,
        },
    }
