"""Persistent mapping from a remote PC's IP to its assigned question set."""

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS host_sets (
    client_ip VARCHAR(45) PRIMARY KEY,
    hostname  VARCHAR(255) NOT NULL,
    set_name  VARCHAR(64)  NOT NULL,
    time      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""


def ensure_table(pool):
    """Safe to call on every startup, including existing exam databases."""
    if pool is None:
        return

    conn = None
    cursor = None
    try:
        conn = pool.get_connection()
        cursor = conn.cursor()
        cursor.execute(CREATE_TABLE_SQL)
    except Exception as e:
        print(f"Warning: could not ensure host_sets table: {e}")
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def record(pool, client_ip, hostname, set_name):
    if pool is None or not client_ip or not set_name:
        return False

    conn = None
    cursor = None
    try:
        conn = pool.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "REPLACE INTO host_sets (client_ip, hostname, set_name) VALUES (%s, %s, %s)",
            (client_ip, hostname, set_name),
        )
        return True
    except Exception as e:
        print(f"Warning: could not record host set: {e}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def lookup(pool, client_ip):
    if pool is None or not client_ip:
        return None

    conn = None
    cursor = None
    try:
        conn = pool.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT set_name FROM host_sets WHERE client_ip = %s "
            "ORDER BY time DESC LIMIT 1",
            (client_ip,),
        )
        row = cursor.fetchone()
        if isinstance(row, dict):
            return row.get("set_name")
        return row[0] if row else None
    except Exception as e:
        print(f"Warning: could not look up host set: {e}")
        return None
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()
