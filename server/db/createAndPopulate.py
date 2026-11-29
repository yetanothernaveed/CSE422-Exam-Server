import re
from pathlib import Path

from .connectToDBServer import connect_to_mysql_server, close_connection_to_mysql_server
from .roster import RosterError, load_roster

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SAFE_DATABASE_NAME = re.compile(r"^[A-Za-z0-9_]+$")


class DatabaseError(Exception):
    """Raised when the exam database cannot be created or populated."""


def _checked_name(database_name):
    database_name = str(database_name)
    if not SAFE_DATABASE_NAME.fullmatch(database_name):
        raise DatabaseError(f"Invalid database name: {database_name}")
    return database_name


def _split_sql_statements(schema):
    """Split a SQL file into statements, ignoring comments and quoted text.

    The C-extension MySQL cursor does not support ``multi=True``, so each
    statement is executed separately by ``apply_schema``.
    """
    statements = []
    buffer = []
    quote = None
    index = 0

    while index < len(schema):
        char = schema[index]

        if quote is not None:
            buffer.append(char)
            if char == "\\" and index + 1 < len(schema):
                buffer.append(schema[index + 1])
                index += 2
                continue
            if char == quote:
                quote = None
        elif char in ("'", '"', "`"):
            quote = char
            buffer.append(char)
        elif schema.startswith("--", index):
            line_end = schema.find("\n", index)
            if line_end == -1:
                break
            index = line_end
        elif char == ";":
            statement = "".join(buffer).strip()
            if statement:
                statements.append(statement)
            buffer = []
        else:
            buffer.append(char)

        index += 1

    statement = "".join(buffer).strip()
    if statement:
        statements.append(statement)
    return statements


def apply_schema(connection, database_name):
    """Run db/schema.sql for a brand new exam database."""
    schema = SCHEMA_PATH.read_text(encoding="utf-8").replace(
        "__DB_NAME__", _checked_name(database_name)
    )
    cursor = connection.cursor()
    try:
        for statement in _split_sql_statements(schema):
            cursor.execute(statement)
    finally:
        cursor.close()
    print(f"Database '{database_name}' created from {SCHEMA_PATH.name}.")


def populate_students(connection, roster_csv, database_name):
    """Import the roster from `roster_csv` into `students`."""
    data = load_roster(roster_csv)
    cursor = connection.cursor()
    try:
        cursor.execute(f"USE {_checked_name(database_name)}")
        print(f"Found {len(data)} student(s) in {roster_csv}. Populating database...")

        for student_id, student_name in data.items():
            cursor.execute(
                "INSERT INTO students (id, name) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE name = VALUES(name)",
                (student_id, student_name),
            )
    finally:
        cursor.close()

    print(f"Database '{database_name}' populated with the roster from {roster_csv}.")
    connection.commit()


def create_and_populate_database(roster_csv, database_name):
    conn = None
    try:
        conn = connect_to_mysql_server()
        if not conn or not conn.is_connected():
            raise DatabaseError("Could not connect to the MySQL server.")

        apply_schema(conn, database_name)
        populate_students(conn, roster_csv, database_name)
    except DatabaseError:
        raise
    except RosterError as e:
        raise DatabaseError(f"Could not load student roster CSV: {e}") from e
    except Exception as e:
        raise DatabaseError(f"Error in create_and_populate_database: {e}") from e
    finally:
        close_connection_to_mysql_server(conn)
