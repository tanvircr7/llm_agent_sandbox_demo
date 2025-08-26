# src/sandbox.py
# A Python sandbox:
# - Runs user code in a fresh subprocess
# - Applies CPU and memory limits via resource
# - Disables networking and file I/O in the child
# - Captures stdout/stderr and returns them
#
# CAVEATS: Not a perfect security boundary. For production, prefer running code
# in ephemeral container/VM with strict isolation

from __future__ import annotations
import os, sys, tempfile, subprocess, textwrap, json, shlex
from dataclasses import dataclass

@dataclass
class SandboxResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool

# RUNNER_TEMPLATE = r"""
# import builtins, sys, types, signal

# # ---- Disable file I/O ----
# def _no_open(*a, **k):
#     raise PermissionError("File I/O is disabled in sandbox.")
# builtins.open = _no_open

# # ---- Disable sockets/network ----
# import socket
# class _NoNetSocket(socket.socket):
#     def __init__(self, *a, **k):
#         raise PermissionError("Network access is disabled in sandbox.")
# socket.socket = _NoNetSocket

# # ---- Remove dangerous modules if imported ----
# for _mod in ["os", "subprocess", "shutil", "pathlib", "pexpect", "pty", "asyncssh"]:
#     sys.modules[_mod] = types.ModuleType("blocked")

# # ---- Set alarm for timeout as a safeguard (process also has resource limits) ----
# def _alarm_handler(signum, frame):
#     raise TimeoutError("Sandbox hard timeout.")
# signal.signal(signal.SIGALRM, _alarm_handler)
# signal.alarm({alarm_seconds})

# # ---- Execute user code ----
# user_code = r\"\"\"
# {user_code}
# \"\"\"

# # Provide a small, controlled global namespace
# _allowed_globals = {{
#     "__name__": "__main__",
#     "__builtins__": builtins,
# }}

# # Execute and print nothing unless the user prints/returns
# try:
#     exec(user_code, _allowed_globals, None)
# except Exception as e:
#     import traceback
#     traceback.print_exc()
# """

RUNNER_TEMPLATE = """
import builtins, sys, types, signal

# ---- Disable file I/O ----
def _no_open(*a, **k):
    raise PermissionError("File I/O is disabled in sandbox.")
builtins.open = _no_open

# ---- Disable sockets/network ----
import socket
class _NoNetSocket(socket.socket):
    def __init__(self, *a, **k):
        raise PermissionError("Network access is disabled in sandbox.")
socket.socket = _NoNetSocket

# ---- Remove dangerous modules if imported ----
for _mod in ["os", "subprocess", "shutil", "pathlib", "pexpect", "pty", "asyncssh"]:
    sys.modules[_mod] = types.ModuleType("blocked")

# ---- Set alarm for timeout as a safeguard (process also has resource limits) ----
def _alarm_handler(signum, frame):
    raise TimeoutError("Sandbox hard timeout.")
signal.signal(signal.SIGALRM, _alarm_handler)
signal.alarm({alarm_seconds})

# ---- Execute user code ----
user_code = {user_code_literal}

_allowed_globals = {{
    "__name__": "__main__",
    "__builtins__": builtins,
}}

try:
    exec(user_code, _allowed_globals, None)
except Exception as e:
    import traceback
    traceback.print_exc()
"""


def run_code_in_sandbox(code:str, timeout_sec:int=6, mem_mb:int=256) -> SandboxResult:
    runner_script = RUNNER_TEMPLATE.format(user_code_literal=repr(code), alarm_seconds=timeout_sec + 1)
    with tempfile.TemporaryDirectory() as td:
        runner_path = os.path.join(td, "runner.py")
        with open(runner_path, "w", encoding="utf-8") as f:
            f.write(runner_script)

        # Build the command to launch an isolated Python
        cmd = [sys.executable, "-I", runner_path]  # -I = isolated mode

        # Pre-exec function to set resource limits on POSIX
        def limit_resources():
            try:
                import resource
                # CPU seconds limit
                resource.setrlimit(resource.RLIMIT_CPU, (timeout_sec, timeout_sec))
                # Address space (virtual memory) limit
                bytes_limit = mem_mb * 1024 * 1024
                resource.setrlimit(resource.RLIMIT_AS, (bytes_limit, bytes_limit))
                # Number of processes (no forking)
                resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
                # File descriptors
                resource.setrlimit(resource.RLIMIT_NOFILE, (16, 16))
            except Exception:
                # On non-POSIX or restricted environments, continue without hard limits
                pass

        try:
            p = subprocess.run(
                cmd,
                cwd=td,
                input=b"",
                capture_output=True,
                timeout=timeout_sec + 2,
                preexec_fn=limit_resources if os.name == "posix" else None,
            )
            return SandboxResult(
                returncode=p.returncode,
                stdout=p.stdout.decode("utf-8", errors="replace"),
                stderr=p.stderr.decode("utf-8", errors="replace"),
                timed_out=False,
            )
        except subprocess.TimeoutExpired as e:
            stdout = e.stdout.decode("utf-8", errors="replace") if e.stdout else ""
            stderr = (e.stderr.decode("utf-8", errors="replace") if e.stderr else "") + "\n[timeout]"
            return SandboxResult(
                returncode=124, stdout=stdout, stderr=stderr, timed_out=True
            )
