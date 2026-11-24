import json
import struct


def receive_exact(conn, length):
    """TCP streams fragment, so keep reading until `length` bytes arrive."""
    data = b""
    while len(data) < length:
        packet = conn.recv(length - len(data))
        if not packet:
            return None
        data += packet
    return data


def receive_json(conn):
    """Read the 4-byte length header, then decode the framed JSON message."""
    header = receive_exact(conn, 4)
    if not header:
        return None

    message_length = struct.unpack("!I", header)[0]
    message_bytes = receive_exact(conn, message_length)
    if not message_bytes:
        print("Client disconnected before sending full message.")
        return None

    return json.loads(message_bytes.decode("utf-8"))
