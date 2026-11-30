"""Question sets: one directory under questions/<exam_id> is one set."""

import base64
import mimetypes
import os
import re
import zlib
from pathlib import Path

# Text is sent verbatim; binary assets are base64 encoded for the JSON/SALP
# transport. Keep these in sync with the extensions jmxd accepts.
TEXT_EXTENSIONS = {".md", ".py", ".java", ".cpp"}
BINARY_EXTENSIONS = {".pdf"}
QUESTION_EXTENSIONS = TEXT_EXTENSIONS | BINARY_EXTENSIONS

WRITABLE_PREFIX = "writable_"

# Base64 expands by 4/3 and the SALP frame limit is 128 MiB. Leave headroom
# for the surrounding JSON so no single response can overflow the frame.
MAX_QUESTION_ASSET_BYTES = 90 * 1024 * 1024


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


def _delivered_filename(file_name, extension):
    """Return the final name jmxd writes inside the question folder.

    The server sends ``file_name`` unchanged, including any ``writable_``
    prefix, so jmxd can decide ownership and permissions. This helper only
    validates the post-prefix name that both sides must agree on.
    """
    final_name = (
        file_name[len(WRITABLE_PREFIX) :]
        if file_name.startswith(WRITABLE_PREFIX)
        else file_name
    )
    invalid = (
        not final_name
        or final_name in (".", "..")
        or any(char in final_name for char in ("/", "\\", "\0"))
        # fs::path(filename).extension() (used by jmxd) treats a lone
        # leading-dot name such as ".pdf" as having no extension.
        or Path(final_name).suffix.lower() != extension
    )
    if invalid:
        raise ValueError(f"Invalid question filename: {file_name!r}")
    return final_name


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
    """List the question files inside each set.

    Supported layouts::

        questions/<exam_id>/<set>/<question>/<file>.py   (example setup)
        questions/<exam_id>/<set>/<question>/brief.pdf   (binary asset)
        questions/<exam_id>/<set>/<file>.py              (flat, still accepted)

    A folder directly inside a set is a question, so its name becomes the
    question ID. Files placed directly in the set use their filename stem as
    the question ID. Each entry also carries the original filename and the
    encoding jmxd should use to write it.
    """
    questions = []
    set_names = [set_name] if set_name else list_sets(questions_folder)
    seen = {}

    for name in set_names:
        set_path = os.path.join(questions_folder, name)
        if not os.path.isdir(set_path):
            continue

        for root, dirs, filenames in os.walk(set_path, followlinks=False):
            # Editor backups and symlinked folders must never be delivered.
            dirs[:] = sorted(
                dir_name
                for dir_name in dirs
                if not dir_name.startswith("~")
                and not os.path.islink(os.path.join(root, dir_name))
            )

            relative_dir = os.path.relpath(root, set_path)
            question_folder = "" if relative_dir == "." else relative_dir.split(os.sep)[0]

            for file_name in sorted(filenames):
                if file_name.startswith("~"):
                    continue
                full_path = os.path.join(root, file_name)
                if os.path.islink(full_path) or not os.path.isfile(full_path):
                    continue

                extension = os.path.splitext(file_name)[1].lower()
                if extension not in QUESTION_EXTENSIONS:
                    continue

                final_name = _delivered_filename(file_name, extension)
                stem = question_folder or os.path.splitext(final_name)[0]
                qid = re.sub(r"[^A-Za-z0-9_-]", "_", stem) or "question"

                # jmxd writes <qid>/<final name>. Two source files that map to
                # the same destination (including after a writable_ prefix is
                # stripped) would overwrite each other, so fail loudly rather
                # than deliver an ambiguous question set.
                key = (name, qid, final_name)
                if key in seen:
                    raise ValueError(
                        f"Duplicate question file '{qid}/{final_name}' in set "
                        f"{name}: {seen[key]} and {full_path}"
                    )
                seen[key] = full_path

                questions.append(
                    {
                        "qid": qid,
                        "set": name,
                        "path": full_path,
                        "filename": file_name,
                        "extension": extension,
                        "encoding": (
                            "base64" if extension in BINARY_EXTENSIONS else "text"
                        ),
                    }
                )

    questions.sort(
        key=lambda item: (
            _natural_key(item["set"]),
            _natural_key(item["qid"]),
            item["extension"],
        )
    )
    return questions


def read_questions(questions_folder, set_name=None):
    """Return question contents in the shape jmxd expects.

    Text files stay UTF-8 strings. Binary assets (currently PDFs) are sent as
    base64 with an explicit encoding, MIME type and byte size so the remote
    can write them byte-for-byte. ``filename`` is always the original name on
    the server, including a ``writable_`` prefix; jmxd strips that prefix and
    makes only those files writable for the exam taker.
    """
    result = []
    total_asset_bytes = 0

    for question in get_questions(questions_folder, set_name):
        if question["encoding"] == "base64":
            with open(question["path"], "rb") as file:
                raw = file.read()
            if len(raw) > MAX_QUESTION_ASSET_BYTES:
                raise ValueError(
                    f"Question asset '{question['filename']}' is too large: "
                    f"{len(raw)} bytes (limit {MAX_QUESTION_ASSET_BYTES})"
                )
            total_asset_bytes += len(raw)
            content = base64.b64encode(raw).decode("ascii")
            mime_type = (
                mimetypes.guess_type(question["filename"])[0]
                or "application/octet-stream"
            )
            raw_size = len(raw)
        else:
            with open(
                question["path"], "r", encoding="utf-8", errors="replace"
            ) as file:
                content = file.read()
            mime_type = "text/plain"
            raw_size = len(content.encode("utf-8"))

        result.append(
            {
                "qid": question["qid"],
                "filename": question["filename"],
                "content": content,
                "extension": question["extension"],
                "encoding": question["encoding"],
                "mime_type": mime_type,
                "size": raw_size,
                "set": question["set"],
            }
        )

    if total_asset_bytes > MAX_QUESTION_ASSET_BYTES:
        raise ValueError(
            "Question assets are too large in aggregate: "
            f"{total_asset_bytes} bytes (limit {MAX_QUESTION_ASSET_BYTES})"
        )
    return result
