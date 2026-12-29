"""Run inside a fresh network namespace: bring the private loopback up, then exec the command.

Started by the executor as `unshare --net --map-current-user --keep-caps -- python -I netns_exec.py ARGV...`.
The namespace has no route to any other host; only its own 127.0.0.1 works (so tests can start local servers).
Capabilities exist only inside the new namespace and are dropped by the exec of a non-root program.
Standard library only; imports nothing from the harness.
"""
import fcntl
import os
import socket
import struct
import sys

SIOCGIFFLAGS, SIOCSIFFLAGS, IFF_UP = 0x8913, 0x8914, 0x1


def loopback_up():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        req = struct.pack("16sH14s", b"lo", 0, b"\0" * 14)
        flags = struct.unpack("16sH14s", fcntl.ioctl(s, SIOCGIFFLAGS, req))[1]
        fcntl.ioctl(s, SIOCSIFFLAGS, struct.pack("16sH14s", b"lo", flags | IFF_UP, b"\0" * 14))
    finally:
        s.close()


if __name__ == "__main__":
    try:
        loopback_up()
    except OSError as e:  # still isolated, just without loopback
        sys.stderr.write(f"[harness] loopback unavailable in network namespace: {e}\n")
    os.execv(sys.argv[1], sys.argv[1:])
