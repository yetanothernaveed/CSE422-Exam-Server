import os

from db import hostSets
from utils import questionSets


def _client_ip(client_addr):
    if isinstance(client_addr, (tuple, list)) and client_addr:
        return client_addr[0]
    return client_addr if client_addr else None


def _resolve_set(payload, user_args, DB_CONN_POOL, client_addr):
    """Return (selected_set, error)."""
    questions_folder = user_args.get("questions_folder")
    set_names = questionSets.list_sets(questions_folder)
    payload = payload if isinstance(payload, dict) else {}

    requested = payload.get("set")
    if requested:
        requested = str(requested).strip()
        if requested not in set_names:
            return None, f"Unknown question set: {requested}"
        return requested, None

    assigned = hostSets.lookup(DB_CONN_POOL, _client_ip(client_addr))
    if assigned and assigned in set_names:
        return assigned, None

    if len(set_names) == 1:
        return set_names[0], None

    # No host mapping available (e.g. server restarted). Keep the command
    # working, but say so explicitly in the response message.
    return None, None


def get_questions(questions_folder, set_name=None):
    """Backward-compatible wrapper around the set-aware question loader."""
    return questionSets.get_questions(questions_folder, set_name)


def get_questions_controller(payload, user_args, DB_CONN_POOL=None, client_addr=None):
    if not user_args or not isinstance(user_args, dict):
        raise ValueError("Get Questions Controller: User arguments must be provided")

    questions_folder = user_args.get("questions_folder")
    if not questions_folder:
        raise ValueError(
            "Get Questions Controller: 'questions_folder' must be provided in user arguments"
        )

    selected_set, error = _resolve_set(payload, user_args, DB_CONN_POOL, client_addr)
    if error:
        return {"status": "ERROR", "message": error}

    questions = questionSets.read_questions(os.fspath(questions_folder), selected_set)

    if selected_set:
        message = (
            f"Questions from set {selected_set} retrieved successfully. "
            "This exam is ungraded."
        )
    else:
        message = (
            "Questions from all sets retrieved successfully (host set could not "
            "be determined). This exam is ungraded."
        )

    return {
        "status": "SUCCESS",
        "message": message,
        "payload": {"set": selected_set, "questions": questions},
    }
