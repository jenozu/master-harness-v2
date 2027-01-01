"""network: false run inside the harness netns: (1) which capabilities the command keeps (netns_exec.py docstring
says they are dropped by exec of a non-root program); (2) can it reach a host-side service over a filesystem Unix
socket (not covered by a network namespace)? (3) TCP to a host-side 127.0.0.1 listener (should fail)."""
from common import *
import socket, threading
PROBE = r"""import socket, sys
caps = [l for l in open('/proc/self/status') if l.startswith(('CapEff', 'CapAmb', 'CapPrm'))]
print('caps:', ' '.join(c.split()[1] for c in caps))
try:
    s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); s.sendall(b'hello from netns'); print('unix:', s.recv(100).decode())
except OSError as e: print('unix failed:', e)
try:
    t = socket.create_connection(('127.0.0.1', int(sys.argv[2])), timeout=2); print('tcp host loopback: CONNECTED')
except OSError as e: print('tcp host loopback failed:', e)
"""
class R(Case):
    def test(self):
        sock = str(self.tmp / "svc.sock")
        us = socket.socket(socket.AF_UNIX); us.bind(sock); us.listen(1)
        ts = socket.socket(); ts.bind(("127.0.0.1", 0)); ts.listen(1); port = ts.getsockname()[1]
        def serve():
            c, _ = us.accept(); data = c.recv(100); c.sendall(b"host service got: " + data); c.close()
        threading.Thread(target=serve, daemon=True).start()
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["p"]}],
                         {"p": {"argv": ["{python}", "probe.py", sock, str(port)]}}, files={"probe.py": PROBE})
        r = h.run_checks(["p"], {"main": self.root}, reuse=False)[0]
        print("run:", r["status"], "network_enforced:", r["record"].get("network_enforced"))
        print(open(h.project.dir / r["record"]["stdout"]["path"]).read().strip())
        print("host shell caps for comparison:", [l.split()[1] for l in open('/proc/self/status') if l.startswith('CapEff')])
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
