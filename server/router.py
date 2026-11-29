from controller.startController import start_controller
from controller.endController import end_controller
from controller.getQuestionsController import get_questions_controller
from controller.submissionController import submit
from controller.getStatsController import get_stats_controller
from controller.getSubmissionsController import (
    get_best_submission_controller,
    get_recent_submissions_controller,
)

UNGRADED_NOTICE = (
    "Hi! I am the CSE422L exam server. This exam is not aut-graded: your submissions "
    "are saved but no scores or verdicts are computed for this course."
)


def router(message_json, user_args, DB_CONN_POOL, client_addr=None):
    message_json = message_json if isinstance(message_json, dict) else {}
    action = message_json.get("action")
    payload = message_json.get("payload")

    if action == "hello":
        return {"status": "SUCCESS", "message": UNGRADED_NOTICE}
    elif action == "start":
        return start_controller(
            payload, user_args, DB_CONN_POOL=DB_CONN_POOL, client_addr=client_addr
        )
    elif action == "end":
        return end_controller(payload, user_args)
    elif action == "get_questions":
        return get_questions_controller(
            payload, user_args, DB_CONN_POOL=DB_CONN_POOL, client_addr=client_addr
        )
    elif action == "submit":
        return submit(payload, user_args, DB_CONN_POOL, client_addr=client_addr)
    elif action == "get_stats":
        return get_stats_controller(payload, DB_CONN_POOL)
    elif action == "get_recent_submissions":
        return get_recent_submissions_controller(
            payload, user_args, DB_CONN_POOL=DB_CONN_POOL, client_addr=client_addr
        )
    elif action == "get_best_submission":
        return get_best_submission_controller(
            payload, user_args, DB_CONN_POOL=DB_CONN_POOL, client_addr=client_addr
        )
    elif action == "get":
        # jmxd never sends this bare action (jmx get requires a subcommand),
        # but handle it explicitly so no CLI path can reach an unknown action.
        return {
            "status": "SUCCESS",
            "message": (
                "Use 'jmx get questions', 'jmx get stats', "
                "'jmx get recent-submissions -q Q1', or "
                "'jmx get best-submission -q Q1'. This exam is ungraded."
            ),
        }
    else:
        return {"status": "ERROR", "message": f"Unknown action: {action}"}
