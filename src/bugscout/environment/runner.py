"""Launch only an analyzer-proposed command after explicit approval."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from bugscout.project_analyzer.models import StartupProposal


@dataclass
class RunningApplication:
    process: subprocess.Popen
    log_path: Path
    command: tuple[str, ...]
    working_directory: Path
    base_url: str


class EnvironmentRunner:
    """Owns one approved child process and guarantees bounded readiness checks."""

    ALLOWED_EXECUTABLES = {"npm", "pnpm", "yarn", "bun", "python", "python3", "streamlit", "uvicorn", "flask"}

    def validate_local_url(self, url: str) -> str:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("BugScout only accepts HTTP(S) URLs bound to localhost or 127.0.0.1.")
        if not parsed.port and parsed.scheme == "http":
            return url.rstrip("/")
        if parsed.port and not 1 <= parsed.port <= 65535:
            raise ValueError("Invalid local port.")
        return url.rstrip("/")

    def _validate_proposal(self, proposal: StartupProposal, approved_command: tuple[str, ...]) -> Path:
        if not proposal.requires_approval:
            raise ValueError("Startup proposal is not marked for approval.")
        if tuple(proposal.command) != tuple(approved_command):
            raise ValueError("Approved command does not exactly match the analyzer proposal.")
        executable_name = Path(approved_command[0]).name.lower().removesuffix(".exe") if approved_command else ""
        if not approved_command or executable_name not in self.ALLOWED_EXECUTABLES:
            raise ValueError("Startup executable is not in BugScout's allowlist.")
        cwd = Path(proposal.working_directory).resolve(strict=True)
        if not cwd.is_dir():
            raise ValueError("Startup working directory is not a directory.")
        return cwd

    @staticmethod
    def _child_environment() -> dict[str, str]:
        # Keep runtime discovery variables, but do not forward arbitrary credentials.
        keep = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PATHEXT"}
        return {key: value for key, value in os.environ.items() if key.upper() in keep}

    def start(self, proposal: StartupProposal, approved_command: tuple[str, ...], base_url: str, log_path: str | Path) -> RunningApplication:
        cwd = self._validate_proposal(proposal, approved_command)
        local_url = self.validate_local_url(base_url)
        executable = approved_command[0]
        if shutil.which(executable) is None:
            raise FileNotFoundError(f"Required executable not found on PATH: {executable}. Install dependencies manually, then retry.")
        log_file = Path(log_path).expanduser().resolve()
        log_file.parent.mkdir(parents=True, exist_ok=True)
        log_handle = log_file.open("ab", buffering=0)
        command: list[str] = list(approved_command)
        if os.name == "nt" and Path(shutil.which(executable) or "").suffix.lower() in {".cmd", ".bat"}:
            # The command is an exact, reviewed analyzer proposal; no user-entered shell text is accepted.
            command = ["cmd.exe", "/d", "/s", "/c", subprocess.list2cmdline(command)]
        kwargs: dict = {"cwd": str(cwd), "env": self._child_environment(), "stdout": log_handle, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL, "shell": False}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True
        try:
            process = subprocess.Popen(command, **kwargs)
        except Exception:
            log_handle.close()
            raise
        log_handle.close()
        return RunningApplication(process, log_file, tuple(approved_command), cwd, local_url)

    def wait_until_ready(self, app: RunningApplication, timeout: float = 45.0, interval: float = 0.5) -> bool:
        if timeout <= 0 or timeout > 180:
            raise ValueError("Readiness timeout must be between 0 and 180 seconds.")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if app.process.poll() is not None:
                return False
            try:
                request = urllib.request.Request(app.base_url, headers={"User-Agent": "BugScout-local-check/0.1"})
                with urllib.request.urlopen(request, timeout=2) as response:
                    if 200 <= response.status < 500:
                        return True
            except (urllib.error.URLError, TimeoutError, OSError):
                pass
            time.sleep(interval)
        return False

    def stop(self, app: RunningApplication, timeout: float = 5.0) -> None:
        if app.process.poll() is not None:
            return
        app.process.terminate()
        try:
            app.process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            app.process.kill()
            app.process.wait(timeout=timeout)
