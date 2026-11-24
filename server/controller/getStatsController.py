def _format_time(value):
    try:
        return value.strftime("%Y-%m-%d %H:%M:%S")
    except AttributeError:
        return str(value)


def get_stats_controller(payload, DB_CONN_POOL):
    """Report submission counts only. This course has no scores."""
    payload = payload if isinstance(payload, dict) else {}
    student_id = payload.get("student_id")
    if not isinstance(student_id, str) or not student_id.strip():
        return {"status": "ERROR", "message": "Missing student_id in payload."}

    student_id = student_id.strip()
    if DB_CONN_POOL is None:
        return {"status": "ERROR", "message": "Database connection is not available."}

    conn = None
    cursor = None
    try:
        conn = DB_CONN_POOL.get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT question_id, COUNT(*) AS total_submissions, MAX(time) AS last_submission "
            "FROM submissions WHERE student_id = %s "
            "GROUP BY question_id ORDER BY question_id",
            (student_id,),
        )
        rows = cursor.fetchall()
    except Exception as e:
        return {"status": "ERROR", "message": str(e)}
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()

    lines = ["-------------------"]
    total_submissions = 0
    for index, row in enumerate(rows, start=1):
        count = row["total_submissions"]
        total_submissions += count
        lines.append(
            f"({index}) Question ID: {row['question_id']}, "
            f"Submissions: {count}, Last: {_format_time(row['last_submission'])}"
        )
    lines.append("-------------------")

    if not rows:
        lines.append("No submissions found yet.")
    else:
        lines.append(f"Total submissions for student {student_id}: {total_submissions}")
    lines.append("This exam is not auto-graded: no scores or verdicts are computed.")

    return {
        "status": "SUCCESS",
        "message": f"Submission counts retrieved for student {student_id} (ungraded).",
        "payload": {"stats": "\n".join(lines) + "\n"},
    }
