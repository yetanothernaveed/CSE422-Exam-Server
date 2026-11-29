import os
import re
import threading

from . import hostSets
from .connectToDBServer import connect_to_mysql_server, close_connection_to_mysql_server
from .createAndPopulate import create_and_populate_database

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

# MySQL Connector/Python refuses to create a pool larger than 32.
MAX_DB_POOL_SIZE = 32
SAFE_DATABASE_NAME = re.compile(r"^[A-Za-z0-9_]+$")


def _configured_pool_size():
    try:
        requested = int(os.getenv("DB_POOL_SIZE", str(MAX_DB_POOL_SIZE)))
    except ValueError:
        requested = MAX_DB_POOL_SIZE
    return max(1, min(requested, MAX_DB_POOL_SIZE))


DB_POOL_SIZE = _configured_pool_size()
DB_CONN_POOL = None


class _PooledConnection:
    """Proxy that releases its pool slot exactly once when closed."""

    def __init__(self, connection, release_slot):
        self._connection = connection
        self._release_slot = release_slot
        self._closed = False
        self._close_lock = threading.Lock()

    def __getattr__(self, name):
        return getattr(self._connection, name)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        with self._close_lock:
            if self._closed:
                return
            self._closed = True
            connection = self._connection
            self._connection = None

        try:
            connection.close()
        finally:
            self._release_slot()


class BlockingConnectionPool:
    """Queue requests when more clients arrive than there are pool slots."""

    def __init__(self, pool, size):
        self._pool = pool
        self._slots = threading.BoundedSemaphore(size)

    def __getattr__(self, name):
        return getattr(self._pool, name)

    def get_connection(self):
        self._slots.acquire()
        try:
            connection = self._pool.get_connection()
        except BaseException:
            self._slots.release()
            raise
        return _PooledConnection(connection, self._slots.release)


def connect_to_mysql_database(database_name, roster_csv):
    """Connect to an exam database, creating it from schema.sql and the roster CSV if absent."""
    import mysql.connector.pooling
    from mysql.connector import Error

    if not SAFE_DATABASE_NAME.fullmatch(str(database_name)):
        raise ValueError(f"Invalid database name: {database_name}")

    if not database_exists(database_name):
        print("Database does not exist. Creating it from db/schema.sql and the CSV roster...")
        create_and_populate_database(roster_csv, database_name)
    else:
        print(f"Database '{database_name}' already exists. Connecting to it...")

    try:
        global DB_CONN_POOL
        pool = mysql.connector.pooling.MySQLConnectionPool(
            pool_name="db_conn_pool",
            pool_size=DB_POOL_SIZE,
            host=os.getenv("DB_HOST"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=database_name,
            autocommit=True,
        )
        DB_CONN_POOL = BlockingConnectionPool(pool, DB_POOL_SIZE)
        hostSets.ensure_table(DB_CONN_POOL)
        return DB_CONN_POOL
    except Error as e:
        raise Error(f"Error while connecting to MySQL database '{database_name}': {e}") from e


def database_exists(database_name):
    conn = None
    cursor = None
    try:
        conn = connect_to_mysql_server()
        if conn and conn.is_connected():
            cursor = conn.cursor()
            cursor.execute(
                "SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s",
                (database_name,),
            )
            return cursor.fetchone() is not None
    finally:
        if cursor is not None:
            cursor.close()
        close_connection_to_mysql_server(conn)
