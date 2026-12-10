import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

from quanta.execution import control as job_control


class ExecutionError(ValueError):
    pass


def run(
    code: str, data: dict, params: dict | None = None, control: job_control.Control | None = None
) -> dict:
    """Execute strategy(data) or strategy(data, params) in the configured sandbox.

    The result carries `arity`, the number of arguments the strategy declared,
    so a caller sweeping parameters can tell when the strategy ignores them.
    With `control`, a stopped job starts no process and kills the one it runs: that
    raises control.Stopped, never ExecutionError, so it is not taken for a strategy error.
    """
    mode = os.getenv("QUANTA_SANDBOX", "guided")
    container = None
    if mode == "docker":
        container = f"quanta-run-{uuid.uuid4().hex}"
        command = [
            "docker",
            "run",
            "--rm",
            "--name",
            container,
            "--network",
            "none",
            "--memory",
            "256m",
            "--memory-swap",
            "256m",
            "--cpus",
            "1",
            "--pids-limit",
            "32",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--user",
            "65534:65534",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=16m",
            "-i",
            "quanta-sandbox:local",
        ]
    elif mode == "guided":
        command = [
            sys.executable,
            "-I",
            str(Path(__file__).with_name("sandbox_worker.py")),
        ]
    else:
        raise ExecutionError("Unknown sandbox mode. Use guided or docker.")
    try:
        # Docker startup/import time is separate from the worker's two-second
        # student-code timer. The guided process has a two-second total timeout.
        result = _call(
            command,
            json.dumps({"code": code, "data": data, "params": params or {}}),
            15 if container else 2,
            control,
        )
        if result.returncode:
            raise ExecutionError(
                "Sandbox process stopped. Check resource limits or start the configured Docker runtime."
            )
        output = json.loads(result.stdout)
        if "error" in output:
            raise ExecutionError(output["error"])
        signals = output.get("signals")
        if (
            not isinstance(signals, list)
            or len(signals) != len(data["close"])
            or any(type(v) not in (bool, int, float) or v not in (0, 1) for v in signals)
        ):
            raise ExecutionError("Return one Boolean long/cash signal for every bar.")
        return output
    except subprocess.TimeoutExpired:
        raise ExecutionError("Execution exceeded the 2-second limit.") from None
    except OSError, json.JSONDecodeError:
        raise ExecutionError("Sandbox runtime unavailable or returned invalid output.") from None
    finally:
        if container:
            try:
                subprocess.run(["docker", "rm", "-f", container], capture_output=True, timeout=3)
            except OSError, subprocess.TimeoutExpired:
                pass


def _call(command, payload, timeout, control) -> subprocess.CompletedProcess:
    """subprocess.run(capture_output=True, text=True) whose process a Control can kill."""
    options = {
        "stdin": subprocess.PIPE,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "env": {
            "PATH": os.environ.get("PATH", ""),
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
        },
    }
    process = control.spawn(command, **options) if control else subprocess.Popen(command, **options)
    with process:
        try:
            stdout, stderr = process.communicate(payload, timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise
        except BaseException:
            process.kill()
            raise
        finally:
            if control:
                control.done(process)
    if control:
        control.check()
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
