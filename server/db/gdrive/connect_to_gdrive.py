import json
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

_CLIENT = None


def get_client():
    """Authorize gspread lazily, using env JSON or a local service-account file."""
    global _CLIENT
    if _CLIENT is not None:
        return _CLIENT

    import gspread
    from google.oauth2.service_account import Credentials

    inline_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
    if inline_json:
        credentials = Credentials.from_service_account_info(
            json.loads(inline_json), scopes=SCOPES
        )
    else:
        key_file = Path(
            os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json")
        ).expanduser()
        if not key_file.is_file():
            raise FileNotFoundError(
                f"Google service-account file not found: {key_file}. "
                "Set GOOGLE_SERVICE_ACCOUNT_FILE or GOOGLE_SERVICE_ACCOUNT_JSON."
            )
        credentials = Credentials.from_service_account_file(
            str(key_file), scopes=SCOPES
        )

    _CLIENT = gspread.authorize(credentials)
    return _CLIENT


def spreadsheet_name():
    return os.getenv("STUDENT_LIST_SPREADSHEET", "all_sections_student_list")


if __name__ == "__main__":
    print("Connected to Google Sheets successfully:", get_client())
