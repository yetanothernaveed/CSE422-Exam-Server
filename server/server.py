import socket
import threading

from router import router
from salp import send, receive
from utils import args, folderStructure

MAX_PENDING_CONNECTIONS = 128


def handle_client(conn, addr, user_args, DB_CONN_POOL):
    """Handle one client connection without blocking the accept loop."""
    try:
        message_json = receive.receive_json(conn)
        if message_json is None:
            return

        print(f"\nReceived Message: {message_json}\n")

        server_response = router(message_json, user_args, DB_CONN_POOL, client_addr=addr)
        send.send_json(conn, server_response)

    except Exception as e:
        print(f"Error handling data: {e}")
        try:
            send.send_json(
                conn,
                {"status": "ERROR", "message": f"Server could not handle request: {e}"},
            )
        except Exception:
            pass
    finally:
        conn.close()
        print(f"Connection with {addr} closed.\n")


def start_server(host="0.0.0.0", port=8080, user_args=None, DB_CONN_POOL=None):
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((host, port))
    server_socket.listen(MAX_PENDING_CONNECTIONS)
    print(f"Server listening on {host}:{port}...")

    try:
        while True:
            conn, addr = server_socket.accept()
            print(f"Connected by {addr}")

            threading.Thread(
                target=handle_client,
                args=(conn, addr, user_args, DB_CONN_POOL),
                daemon=True,
            ).start()

    except KeyboardInterrupt:
        print("\nShutting down server.")
    finally:
        server_socket.close()


def build_exam_id(user_args):
    return (
        f"{user_args['course']}_"
        f"{user_args['semester']}{user_args['year']}_"
        f"section{user_args['section']}_"
        f"quiz{user_args['quiz_number']}"
    )


if __name__ == "__main__":
    from db.connectToDB import connect_to_mysql_database

    user_args = args.take_args()
    user_args["exam_id"] = build_exam_id(user_args)

    user_args["questions_folder"], user_args["responses_folder"] = (
        folderStructure.validate(
            user_args["questions_folder_root"],
            user_args["responses_folder_root"],
            user_args["exam_id"],
        )
    )

    DB_CONN_POOL = connect_to_mysql_database(
        database_name=user_args["exam_id"],
        roster_csv=user_args["roster_csv"],
    )
    start_server(user_args=user_args, DB_CONN_POOL=DB_CONN_POOL)
