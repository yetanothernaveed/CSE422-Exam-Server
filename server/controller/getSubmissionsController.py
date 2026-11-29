import os

from db import hostSets

MAX_RECENT_SUBMISSIONS = 3


def _no_submissions_message(student_id, qid):
    return (
        f"No submissions found for student ID '{student_id}' "
        f"with question ID '{qid}'. This exam is ungraded."
    )


def _validate_request(payload, user_args):
    """Return (student_id, qid, responses_folder, error) for a query."""
    payload = payload if isinstance(payload, dict) else {}
    user_args = user_args if isinstance(user_args, dict) else {}

    student_id = payload.get("student_id")
    qid = payload.get("qid")

    if not isinstance(student_id, str) or not student_id.strip():
        return None, None, None, "Missing or invalid student_id in payload."
    if not isinstance(qid, str) or not qid.strip():
        return None, None, None, "Missing or invalid qid in payload."

    responses_folder = user_args.get("responses_folder")
    if not isinstance(responses_folder, (str, os.PathLike)):
        return None, None, None, "Missing responses_folder in server arguments."
    responses_folder = os.fspath(responses_folder)
    if not responses_folder:
        return None, None, None, "Missing responses_folder in server arguments."

    student_id = student_id.strip()
    qid = qid.strip()

    # Both values are path components, so reject anything that could escape
    # the responses folder before touching the filesystem.
    for value in (student_id, qid):
        if (
            value in (".", "..")
            or os.path.basename(value) != value
            or "/" in value
            or "\\" in value
        ):
            return None, None, None, "Invalid student_id or qid."

    return student_id, qid, responses_folder, None


def _client_ip(client_addr):
    if isinstance(client_addr, (tuple, list)) and client_addr:
        return client_addr[0]
    return client_addr if client_addr else None


def _candidate_folders(responses_folder, student_id, selected_set):
    """Folders to search, most likely first.

    The mapped set is checked first. If it is unknown or has no files, the
    other set folders and the old flat layout are still checked so a student
    can always retrieve what was saved.
    """
    candidates = []
    if selected_set:
        candidates.append(
            (selected_set, os.path.join(responses_folder, selected_set, student_id))
        )

    try:
        set_names = sorted(
            name
            for name in os.listdir(responses_folder)
            if not name.startswith("~")
            and name != student_id
            and os.path.isdir(os.path.join(responses_folder, name))
        )
    except OSError:
        set_names = []

    for name in set_names:
        if name != selected_set:
            candidates.append((name, os.path.join(responses_folder, name, student_id)))

    candidates.append((None, os.path.join(responses_folder, student_id)))
    return candidates


def _find_submissions(qid, folder, set_name):
    """Return all submission files for `qid` in `folder`, newest first."""
    if not os.path.isdir(folder):
        return []

    submissions = []
    with os.scandir(folder) as entries:
        for entry in entries:
            if not entry.name.startswith(f"{qid}_"):
                continue
            if not entry.is_file(follow_symlinks=False):
                continue

            try:
                modified = entry.stat(follow_symlinks=False).st_mtime
                with open(entry.path, "r", encoding="utf-8", errors="replace") as file:
                    content = file.read()
            except OSError:
                continue

            submissions.append(
                {
                    "filename": entry.name,
                    "content": content,
                    "extension": os.path.splitext(entry.name)[1].lower(),
                    "_modified": modified,
                    "_set": set_name,
                }
            )

    return submissions


def _get_submissions(payload, user_args, best_only, DB_CONN_POOL=None, client_addr=None):
    student_id, qid, responses_folder, error = _validate_request(payload, user_args)
    if error:
        return {"status": "ERROR", "message": error}

    selected_set = hostSets.resolve_set(DB_CONN_POOL, client_ip=_client_ip(client_addr))
    limit = 1 if best_only else MAX_RECENT_SUBMISSIONS

    submissions = []
    seen_filenames = set()
    for index, (set_name, folder) in enumerate(
        _candidate_folders(responses_folder, student_id, selected_set)
    ):
        found = _find_submissions(qid, folder, set_name)
        if found and selected_set and index == 0:
            # The caller's own set wins whenever it has submissions; only
            # search the other sets when this PC has nothing of its own.
            submissions = found
            break
        for submission in found:
            if submission["filename"] in seen_filenames:
                continue
            seen_filenames.add(submission["filename"])
            submissions.append(submission)

    # Filenames carry UTC timestamps, but use the mtime for ordering with the
    # filename as a deterministic tie-breaker.
    submissions.sort(
        key=lambda item: (item["_modified"], item["filename"]), reverse=True
    )
    submissions = submissions[:limit]

    found_set = None
    for submission in submissions:
        found_set = submission.pop("_set")
        submission.pop("_modified")

    if not submissions:
        return {
            "status": "SUCCESS",
            "message": _no_submissions_message(student_id, qid),
            "payload": {"submissions": []},
        }

    set_hint = f" from set {found_set}" if found_set else ""
    if best_only:
        message = (
            f"Retrieved the most recently saved ungraded submission for student ID "
            f"'{student_id}' and question ID '{qid}'{set_hint}. There are no scores, so "
            "'best' means newest."
        )
    else:
        message = (
            f"Retrieved {len(submissions)} recent ungraded submission(s) for student ID "
            f"'{student_id}' and question ID '{qid}'{set_hint}."
        )

    return {
        "status": "SUCCESS",
        "message": message,
        "payload": {"submissions": submissions},
    }


def get_recent_submissions_controller(payload, user_args, DB_CONN_POOL=None, client_addr=None):
    return _get_submissions(
        payload, user_args, best_only=False, DB_CONN_POOL=DB_CONN_POOL, client_addr=client_addr
    )


def get_best_submission_controller(payload, user_args, DB_CONN_POOL=None, client_addr=None):
    return _get_submissions(
        payload, user_args, best_only=True, DB_CONN_POOL=DB_CONN_POOL, client_addr=client_addr
    )
