"""Run inside a fresh network namespace: bring the private loopback up, then exec the command.

Started by the executor as `unshare --net --map-current-user --keep-caps -- python -I netns_exec.py ARGV...`.
The namespace has no route to any other host; only its own 127.0.0.1 works (so tests can start local servers).
Capabilities exist only inside the new namespace; ambient capabilities are cleared before the exec, so a
non-root program runs without them. A filesystem Unix socket to a host service is still reachable (the
namespace isolates the network, not the filesystem).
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


def drop_capabilities():
    """Clear ambient capabilities (set by unshare --keep-caps) so the exec'd program has none."""
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    PR_CAP_AMBIENT, PR_CAP_AMBIENT_CLEAR_ALL = 47, 4
    libc.prctl(PR_CAP_AMBIENT, PR_CAP_AMBIENT_CLEAR_ALL, 0, 0, 0)


if __name__ == "__main__":
    try:
        loopback_up()
    except OSError as e:  # still isolated, just without loopback
        sys.stderr.write(f"[harness] loopback unavailable in network namespace: {e}\n")
    try:
        drop_capabilities()
    except (OSError, AttributeError):
        pass
    os.execv(sys.argv[1], sys.argv[1:])
