import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


def connect_to_mysql_server():
    """Connect to the MySQL server itself (no database selected)."""
    import mysql.connector
    from mysql.connector import Error

    try:
        conn = mysql.connector.connect(
            host=os.getenv("DB_HOST"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            autocommit=True,
        )
        if conn.is_connected():
            return conn
    except Error as e:
        raise Error(f"Error while connecting to MySQL: {e}") from e

    return None


def close_connection_to_mysql_server(conn):
    try:
        if conn and conn.is_connected():
            conn.close()
    except Exception as e:
        raise RuntimeError(f"Error closing MySQL server connection object: {e}") from e
