"""Exercise a disposable NFS fixture on a specified loopback port."""
import itertools
import socket
import struct
import sys
import time

port = int(sys.argv[1])
expected_nonempty_status = int(sys.argv[2])
xids = itertools.count(1)

def uints(*values):
    return struct.pack(f">{len(values)}I", *values)

def opaque(value):
    return uints(len(value)) + value + b"\0" * ((-len(value)) % 4)

def take_exact(connection, size):
    parts = bytearray()
    while len(parts) < size:
        chunk = connection.recv(size - len(parts))
        if not chunk:
            raise EOFError("RPC stream ended early")
        parts.extend(chunk)
    return bytes(parts)

def rpc(program, procedure, arguments):
    xid = next(xids)
    request = uints(xid, 0, 2, program, 3, procedure, 0, 0, 0, 0) + arguments
    with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
        connection.sendall(uints(0x80000000 | len(request)) + request)
        reply = bytearray()
        while True:
            fragment, = struct.unpack(">I", take_exact(connection, 4))
            reply.extend(take_exact(connection, fragment & 0x7FFFFFFF))
            if fragment & 0x80000000:
                break
    assert struct.unpack_from(">III", reply) == (xid, 1, 0), "RPC not accepted"
    _, verifier_length = struct.unpack_from(">II", reply, 12)
    offset = 20 + ((verifier_length + 3) // 4) * 4
    accepted, status = struct.unpack_from(">II", reply, offset)
    assert accepted == 0, f"RPC accept status {accepted}"
    return status, reply[offset+8:]

def handle(result):
    status, body = result
    assert status == 0, f"NFS status {status}"
    size, = struct.unpack_from(">I", body)
    return opaque(body[4:4 + size])

deadline = time.monotonic() + 10
while True:
    try:
        root = handle(rpc(100005, 1, opaque(b"/")))
        break
    except (OSError, EOFError):
        if time.monotonic() >= deadline:
            raise
        time.sleep(0.25)
folder = root + opaque(b"series")
child = handle(rpc(100003, 3, folder))
status, _ = rpc(100003, 13, folder)
assert status == expected_nonempty_status, f"nonempty RMDIR returned {status}"
print("RMDIR on nonempty folder:", status)
if status == 66:
    assert rpc(100003, 12, child + opaque(b"episode"))[0] == 0
    assert rpc(100003, 13, folder)[0] == 0
    assert rpc(100003, 3, folder)[0] == 2
    assert rpc(100003, 3, root + opaque(b"keep"))[0] == 0
    print("Recursive removal sequence and unrelated file verified")
