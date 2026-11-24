def end_controller(payload, user_args=None):
    """Acknowledge `jmx end`. The daemon owns the local session cleanup."""
    payload = payload if isinstance(payload, dict) else {}
    return {
        "status": "SUCCESS",
        "server_action": "END",
        "message": (
            f"End action processed successfully for student "
            f"{payload.get('student_id', 'unknown')}. This exam is ungraded: "
            "saved submissions are kept but never scored."
        ),
    }
