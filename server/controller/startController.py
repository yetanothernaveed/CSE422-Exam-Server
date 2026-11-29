import os
import threading

from controller.getQuestionsController import get_questions_controller
from db import connectToDB, hostSets
from db.createAndPopulate import DatabaseError
from utils import questionSets
from utils.promptWindow import request_approval_dialog

UNGRADED_NOTICE = (
    "This is an ungraded exam: your submissions are saved but no score or "
    "verdict is computed."
)

# Starting a session is read-then-write. Serialize per hostname so two
# requests for the same PC cannot both pass the attendance check.
_session_locks_guard = threading.Lock()
_session_locks = {}


def _get_session_lock(hostname):
    with _session_locks_guard:
        lock = _session_locks.get(hostname)
        if lock is None:
            lock = threading.Lock()
            _session_locks[hostname] = lock
        return lock


def _format_session_time(value):
    try:
        return value.strftime("%Y-%m-%d %H:%M:%S")
    except AttributeError:
        return str(value)


def _is_plain_component(value):
    if not isinstance(value, str) or not value.strip():
        return False
    value = value.strip()
    return (
        value not in (".", "..")
        and os.path.basename(value) == value
        and "/" not in value
        and "\\" not in value
    )


def _build_session_approval_request(hostname, student_id, previous_sessions):
    last_student_id, last_time = previous_sessions[0]
    other_students = sorted({sid for sid, _ in previous_sessions if sid != student_id})
    is_restart = any(sid == student_id for sid, _ in previous_sessions)

    if other_students and is_restart:
        title = "Session Restart / Override Request"
    elif other_students:
        title = "Session Override Request"
    else:
        title = "Session Restart Request"

    lines = [
        f"Session approval required for hostname '{hostname}'.",
        "",
        f"Last person to use this PC: Student ID '{last_student_id}' "
        f"at {_format_session_time(last_time)}.",
    ]

    additional_other_students = [sid for sid in other_students if sid != last_student_id]
    if additional_other_students:
        lines.append(
            "Other student ID(s) who have used this PC: "
            + ", ".join(additional_other_students) + "."
        )
    if is_restart:
        lines.append(
            f"Student ID '{student_id}' has already started this exam on this PC."
        )

    lines.extend(
        [
            "",
            f"Student ID '{student_id}' is requesting to start this exam on this PC.",
            "Approve only for a legitimate restart or a valid reason for reassigning the PC.",
            "Otherwise, treat this as a possible academic integrity violation.",
            "",
            "Would you like to approve this session start?",
        ]
    )
    return title, "\n".join(lines)


def start_controller(payload, user_args=None, DB_CONN_POOL=None, client_addr=None):
    if not user_args or not isinstance(user_args, dict):
        raise ValueError("Start Controller: User arguments must be provided")

    payload = payload if isinstance(payload, dict) else {}
    student_id = payload.get("student_id")
    hostname = payload.get("hostname")

    if not _is_plain_component(student_id):
        return {
            "status": "ERROR",
            "message": "A valid student_id is required to start a session.",
        }
    if not isinstance(hostname, str) or not hostname.strip():
        return {
            "status": "ERROR",
            "message": "Both student_id and hostname are required to start a session.",
        }
    student_id = student_id.strip()
    hostname = hostname.strip()

    pool = DB_CONN_POOL or connectToDB.DB_CONN_POOL
    if not pool:
        raise DatabaseError("Database connection is not established. Please connect first.")

    conn = None
    cursor = None
    try:
        conn = pool.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM students WHERE id = %s", (student_id,))
        found = cursor.fetchone()

        if not (found and isinstance(found, tuple) and len(found) >= 2):
            print(f"Student {student_id} not found in the database.")
            return {
                "status": "ERROR",
                "message": f"Student with id {student_id} was not found in student list.",
            }

        set_names = questionSets.list_sets(user_args.get("questions_folder"))
        if not set_names:
            return {
                "status": "ERROR",
                "message": "No question sets found in the exam's questions folder.",
            }
        assigned_set = questionSets.assign_set(hostname, set_names)
        client_ip = (
            client_addr[0]
            if isinstance(client_addr, (tuple, list)) and client_addr
            else None
        )
        hostSets.record(pool, client_ip, hostname, assigned_set)
        print(f"Host {hostname} assigned question set {assigned_set}.")

        with _get_session_lock(hostname):
            cursor.execute(
                "SELECT student_id, time FROM sessions WHERE hostname = %s "
                "ORDER BY time DESC, student_id ASC",
                (hostname,),
            )
            previous_sessions = cursor.fetchall()

            if previous_sessions:
                title, prompt_msg = _build_session_approval_request(
                    hostname, student_id, previous_sessions
                )
                if not request_approval_dialog(title, prompt_msg):
                    last_student_id = previous_sessions[0][0]
                    print(f"Approval denied for hostname {hostname}.")
                    return {
                        "status": "ERROR",
                        "message": (
                            f"Session approval was denied for hostname {hostname}. "
                            f"The last person to use this PC was Student ID "
                            f"{last_student_id}."
                        ),
                    }

            cursor.execute(
                "REPLACE INTO sessions (hostname, student_id) VALUES (%s, %s)",
                (hostname, student_id),
            )
            print(f"Session started for student {student_id} on hostname {hostname}.")

        # Keep each set's submissions separate under the exam folder.
        student_folder = os.path.join(
            os.fspath(user_args["responses_folder"]), assigned_set, student_id
        )
        os.makedirs(student_folder, exist_ok=True)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()

    questions_payload = dict(payload)
    questions_payload["set"] = assigned_set
    questions_response = get_questions_controller(
        questions_payload, user_args, DB_CONN_POOL=pool, client_addr=client_addr
    )
    if questions_response.get("status") != "SUCCESS":
        return questions_response

    return {
        "status": "SUCCESS",
        "message": (
            f"Student {student_id} found on {hostname}. "
            f"Assigned question set {assigned_set}. {UNGRADED_NOTICE}"
        ),
        "payload": {
            "student_id": found[0],
            "student_name": found[1],
            "exam_id": user_args.get("exam_id"),
            "set": assigned_set,
            "total_sets": len(set_names),
            "questions": questions_response["payload"]["questions"],
            "notice": UNGRADED_NOTICE,
        },
    }
