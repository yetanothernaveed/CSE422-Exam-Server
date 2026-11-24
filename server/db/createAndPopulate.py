import re
from pathlib import Path

from .connectToDBServer import connect_to_mysql_server, close_connection_to_mysql_server
from .gdrive import student_list

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SAFE_DATABASE_NAME = re.compile(r"^[A-Za-z0-9_]+$")


class DatabaseError(Exception):
    """Raised when the exam database cannot be created or populated."""


def _checked_name(database_name):
    database_name = str(database_name)
    if not SAFE_DATABASE_NAME.fullmatch(database_name):
        raise DatabaseError(f"Invalid database name: {database_name}")
    return database_name


def apply_schema(connection, database_name):
    """Run db/schema.sql for a brand new exam database."""
    schema = SCHEMA_PATH.read_text(encoding="utf-8").replace(
        "__DB_NAME__", _checked_name(database_name)
    )
    cursor = connection.cursor()
    try:
        for _ in cursor.execute(schema, multi=True):
            pass
    finally:
        cursor.close()
    print(f"Database '{database_name}' created from {SCHEMA_PATH.name}.")


def populate_students(connection, section, database_name):
    """Import the section's roster from Google Sheets into `students`."""
    cursor = connection.cursor()
    try:
        cursor.execute(f"USE {_checked_name(database_name)}")
        data = student_list.StudentDataSingleton.get_student_list(section=section)
        print(f"Found {len(data)} student(s) in section {section}. Populating database...")

        for student_id, student_name in data.items():
            cursor.execute(
                "INSERT INTO students (id, name) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE name = VALUES(name)",
                (student_id, student_name),
            )
    finally:
        cursor.close()

    print(f"Database '{database_name}' populated with the section {section} roster.")
    connection.commit()


def create_and_populate_database(section, database_name):
    conn = None
    try:
        conn = connect_to_mysql_server()
        if not conn or not conn.is_connected():
            raise DatabaseError("Could not connect to the MySQL server.")

        apply_schema(conn, database_name)
        populate_students(conn, section, database_name)
    except DatabaseError:
        raise
    except Exception as e:
        raise DatabaseError(f"Error in create_and_populate_database: {e}") from e
    finally:
        close_connection_to_mysql_server(conn)
