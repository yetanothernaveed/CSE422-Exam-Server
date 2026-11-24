import json
import struct


def send_json(conn, message):
    """Send a 4-byte big-endian length prefix followed by UTF-8 JSON."""
    message_bytes = json.dumps(message).encode("utf-8")
    header = struct.pack("!I", len(message_bytes))
    conn.sendall(header + message_bytes)
    print(f"Sent response of {len(message_bytes)} bytes back to client.")
