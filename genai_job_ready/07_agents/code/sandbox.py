"""Running model-written code: what a plain subprocess limit stops, and what it does not.

Linux only; the network block needs root (`unshare`). This is a teaching demo, NOT a sandbox you
may expose to users: the last three probes show code getting out. Use a container with no network and a non-root user, a microVM, or a hosted
sandbox.
"""
import resource
import shutil
import subprocess
import sys
import tempfile


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))                       # seconds of CPU
    resource.setrlimit(resource.RLIMIT_AS, (512 * 2**20,) * 2)            # memory
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 * 2**20,) * 2)           # largest file it may write


def run_code(code, timeout=5):
    command = [sys.executable, "-I", "-B", "-c", code]                    # -I: ignore env and user site
    if shutil.which("unshare"):
        command = ["unshare", "--net", *command]                          # empty network namespace
    with tempfile.TemporaryDirectory() as folder:
        try:
            p = subprocess.run(command, cwd=folder, env={}, preexec_fn=limits, timeout=timeout,
                               capture_output=True, text=True)
        except subprocess.TimeoutExpired:
            return "timeout"
    lines = (p.stdout or p.stderr).strip().splitlines()
    return lines[-1] if lines else f"killed by signal {-p.returncode}"


PROBES = {
    "normal work": "print(sum(range(10)))",
    "endless loop": "while True: pass",
    "sleep": "import time; time.sleep(60)",
    "eat memory": "x = bytearray(2 * 10**9)",
    "read env secrets": "import os; print(sorted(os.environ))",
    "open network": "import socket; socket.create_connection(('1.1.1.1', 443), 2)",
    "read a system file": "print(open('/etc/hostname').read()[:0] + 'READ OK: files are NOT protected')",
    # An empty env is not enough: run as the same user, the code can read the parent's environment.
    "read parent's env": "import os; open(f'/proc/{os.getppid()}/environ','rb').read(); "
                         "print('READ OK: the parent secrets are NOT protected')",
    # Run as root, the code can also step back into the parent's network.
    "rejoin the network": "import os,socket; fd=os.open(f'/proc/{os.getppid()}/ns/net', os.O_RDONLY); "
                          "os.setns(fd, os.CLONE_NEWNET); "
                          "print('REJOINED' if len(socket.if_nameindex()) > 1 else 'only loopback')",
}

if __name__ == "__main__":
    for name, code in PROBES.items():
        print(f"{name:20} {run_code(code)}")
