import sys
import subprocess
import tempfile
import time
import os
import json
import shutil
import textwrap
from typing import Dict, Any, List, Optional

from app.services.analyzer import security_policy_scan

MAX_OUTPUT_CHARS = 8000
META_PREFIX = "__DIVERGE_META__|"

# Minimal, explicit environment for the child process.
def _child_env() -> Dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "TEMP": os.environ.get("TEMP", tempfile.gettempdir()),
        "TMP": os.environ.get("TMP", tempfile.gettempdir()),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    # Windows needs SystemRoot for the interpreter to boot.
    for key in ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def _truncate(text: str) -> str:
    if text is None:
        return ""
    if len(text) > MAX_OUTPUT_CHARS:
        return text[:MAX_OUTPUT_CHARS] + f"\n...[truncated {len(text) - MAX_OUTPUT_CHARS} chars]"
    return text


def _matches_expected(stdout: str, expected_output: str) -> bool:
    """Exact match, substring match, or membership in a JSON array of acceptable values."""
    expected = (expected_output or "").strip()
    actual = (stdout or "").strip()
    if expected.startswith("["):
        try:
            options = json.loads(expected)
            if isinstance(options, list) and options and all(isinstance(o, str) for o in options):
                return actual in options
        except (ValueError, TypeError):
            pass
    if actual == expected:
        return True
    return expected != "" and expected in actual


class SecureSandbox:
    """
    Executes code strictly in isolated subprocesses with timeout and resource guards.

    Security layers:
      1. Static allow-list scan (imports/calls) BEFORE anything is executed.
      2. Isolated interpreter flags (`-I`: no env vars, no user site, no script dir).
      3. Scrubbed minimal child environment.
      4. Private temporary working directory, removed after every run.
      5. Hard wall-clock timeout.
      6. Truncated stdout/stderr to prevent output floods.

    Never executes untrusted code in the main server process.
    """

    def __init__(self, timeout_seconds: float = 3.0):
        self.timeout_seconds = timeout_seconds

    def execute_python_code(
        self,
        code: str,
        test_input_setup: str,
        expected_output: str,
        timeout_seconds: Optional[float] = None,
        python_flags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        timeout = timeout_seconds or self.timeout_seconds
        # Interpreter flags come from server-side pack definitions only;
        # keep a strict allow-list so this can never become an escape hatch.
        _ALLOWED_FLAGS = {"-O"}
        flags = [f for f in (python_flags or [])
                 if isinstance(f, str) and f in _ALLOWED_FLAGS]

        if not code or not code.strip():
            return {
                "status": "NOT TESTED",
                "actual_output": None,
                "execution_time_ms": 0.0,
                "body_time_ms": 0.0,
                "memory_usage_kb": 0.0,
                "error_message": "No executable code provided in proposal (spec-only submission)",
            }

        # Layer 1: static security policy scan — block before executing.
        violations = security_policy_scan(code)
        if violations:
            detail = "; ".join(
                f"{v['type']}:{v.get('module') or v.get('call')} ({v['reason']})" for v in violations
            )
            return {
                "status": "ERROR",
                "actual_output": None,
                "execution_time_ms": 0.0,
                "body_time_ms": 0.0,
                "memory_usage_kb": 0.0,
                "error_message": f"SECURITY_BLOCKED: execution refused by static policy scan — {detail}",
            }

        # Compile check first so syntax errors are reported as ERROR, not crashes.
        try:
            compile(code, "<proposal>", "exec")
        except SyntaxError as e:
            return {
                "status": "ERROR",
                "actual_output": None,
                "execution_time_ms": 0.0,
                "body_time_ms": 0.0,
                "memory_usage_kb": 0.0,
                "error_message": f"SyntaxError: {e.msg} (line {e.lineno})",
            }

        indented_setup = textwrap.indent((test_input_setup or "").strip(), "    ")
        if not indented_setup:
            indented_setup = "    pass"

        wrapper_code = (
            "import sys\n"
            "import time\n"
            "import tracemalloc\n"
            "\n"
            f"{code}\n"
            "\n"
            "# DIVERGE test harness: measures only the test body, not interpreter boot.\n"
            "_dv_body_ms = 0.0\n"
            "_dv_peak_kb = 0\n"
            "tracemalloc.start()\n"
            "_dv_t0 = time.perf_counter()\n"
            "try:\n"
            f"{indented_setup}\n"
            "except BaseException as _dv_e:\n"
            "    tracemalloc.stop()\n"
            "    print('RUNTIME_ERROR: %s: %s' % (type(_dv_e).__name__, _dv_e), file=sys.stderr)\n"
            "    sys.exit(1)\n"
            "_dv_body_ms = (time.perf_counter() - _dv_t0) * 1000.0\n"
            "_dv_cur, _dv_peak = tracemalloc.get_traced_memory()\n"
            "tracemalloc.stop()\n"
            "_dv_peak_kb = int(_dv_peak / 1024)\n"
            "print('__DIVERGE_META__|%0.3f|%d' % (_dv_body_ms, _dv_peak_kb))\n"
        )

        workdir = tempfile.mkdtemp(prefix="diverge_sbx_")
        temp_path = os.path.join(workdir, "solution.py")
        with open(temp_path, "w", encoding="utf-8") as temp_file:
            temp_file.write(wrapper_code)

        start_time = time.perf_counter()
        try:
            cmd = [sys.executable, *flags, "-I", temp_path]
            kwargs: Dict[str, Any] = dict(
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                cwd=workdir,
                env=_child_env(),
            )
            if os.name == "nt":
                kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            result = subprocess.run(cmd, **kwargs)
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0

            stdout = _truncate((result.stdout or "").strip())
            stderr = _truncate((result.stderr or "").strip())

            # Extract harness telemetry line.
            body_ms = None
            peak_kb = 0.0
            lines = stdout.splitlines()
            kept: List[str] = []
            for ln in lines:
                if ln.startswith(META_PREFIX):
                    parts = ln[len(META_PREFIX):].split("|")
                    try:
                        body_ms = float(parts[0])
                        peak_kb = float(parts[1])
                    except (ValueError, IndexError):
                        pass
                else:
                    kept.append(ln)
            stdout_clean = "\n".join(kept).strip()

            if result.returncode != 0:
                if "RUNTIME_ERROR:" in stderr:
                    status = "ERROR"
                    err = stderr.strip()
                elif "SyntaxError" in stderr or "IndentationError" in stderr:
                    status = "ERROR"
                    err = stderr.strip()
                elif "KeyboardInterrupt" in stderr or "SystemExit" in stderr:
                    status = "ERROR"
                    err = stderr.strip()
                else:
                    status = "FAILED"
                    err = stderr.strip() if stderr.strip() else f"Process exited with code {result.returncode}"
                return {
                    "status": status,
                    "actual_output": stdout_clean if stdout_clean else None,
                    "execution_time_ms": round(elapsed_ms, 2),
                    "body_time_ms": round(body_ms, 2) if body_ms is not None else round(elapsed_ms, 2),
                    "memory_usage_kb": round(peak_kb, 1),
                    "error_message": err,
                }

            is_passed = _matches_expected(stdout_clean, expected_output)
            return {
                "status": "PASSED" if is_passed else "FAILED",
                "actual_output": stdout_clean,
                "execution_time_ms": round(elapsed_ms, 2),
                "body_time_ms": round(body_ms, 2) if body_ms is not None else round(elapsed_ms, 2),
                "memory_usage_kb": round(peak_kb, 1),
                "error_message": None if is_passed
                else f"Expected: '{expected_output}' but got: '{stdout_clean}'",
            }

        except subprocess.TimeoutExpired:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return {
                "status": "FAILED",
                "actual_output": None,
                "execution_time_ms": round(elapsed_ms, 2),
                "body_time_ms": round(elapsed_ms, 2),
                "memory_usage_kb": 0.0,
                "error_message": f"Execution timed out after {timeout}s "
                                 "(infinite loop or catastrophic backtracking detected)",
            }
        except Exception as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return {
                "status": "ERROR",
                "actual_output": None,
                "execution_time_ms": round(elapsed_ms, 2),
                "body_time_ms": round(elapsed_ms, 2),
                "memory_usage_kb": 0.0,
                "error_message": f"Sandbox supervisor exception: {type(e).__name__}: {e}",
            }
        finally:
            shutil.rmtree(workdir, ignore_errors=True)


def _default_timeout() -> float:
    """Timeout comes from the environment so .env.example stays truthful."""
    try:
        return float(os.environ.get("SANDBOX_TIMEOUT_SECONDS", "3.0"))
    except (TypeError, ValueError):
        return 3.0


sandbox = SecureSandbox(timeout_seconds=_default_timeout())
