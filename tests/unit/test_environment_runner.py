import sys
from pathlib import Path

import pytest

from bugscout.environment.runner import EnvironmentRunner
from bugscout.project_analyzer.models import StartupProposal


def proposal(tmp_path, command=None):
    return StartupProposal(tuple(command or (sys.executable, "-c", "import time; time.sleep(30)")), str(tmp_path), "test", "test")


def test_requires_exact_approved_command(tmp_path):
    runner = EnvironmentRunner()
    p = proposal(tmp_path)
    with pytest.raises(ValueError, match="does not exactly match"):
        runner.start(p, (sys.executable, "-c", "print('no')"), "http://127.0.0.1:8000", tmp_path / "run.log")


def test_rejects_external_url(tmp_path):
    runner = EnvironmentRunner()
    with pytest.raises(ValueError, match="localhost"):
        runner.start(proposal(tmp_path), proposal(tmp_path).command, "https://example.com", tmp_path / "run.log")


def test_start_and_stop_after_approval(tmp_path):
    runner = EnvironmentRunner()
    p = proposal(tmp_path)
    app = runner.start(p, p.command, "http://127.0.0.1:8000", tmp_path / "run.log")
    assert app.process.poll() is None
    runner.stop(app)
    assert app.process.poll() is not None


def test_proposal_cannot_disable_approval(tmp_path):
    runner = EnvironmentRunner()
    p = StartupProposal((sys.executable, "-c", "pass"), str(tmp_path), "test", "test", False)
    with pytest.raises(ValueError, match="approval"):
        runner.start(p, p.command, "http://127.0.0.1:8000", tmp_path / "run.log")
