from pathlib import Path

from bugscout import cli


def test_activate_opens_new_powershell_with_virtualenv(monkeypatch, tmp_path, capsys):
    venv = tmp_path / ".venv"
    scripts = venv / "Scripts"
    scripts.mkdir(parents=True)
    activate = scripts / "Activate.ps1"
    activate.write_text("# test activation script", encoding="utf-8")

    calls = []
    monkeypatch.setattr(cli.sys, "platform", "win32")
    monkeypatch.setattr(cli.sys, "prefix", str(venv))
    monkeypatch.setattr(cli.shutil, "which", lambda name: "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")
    monkeypatch.setattr(cli.subprocess, "Popen", lambda args, cwd: calls.append((args, cwd)))

    assert cli._open_activated_shell() == 0
    assert calls == [
        (
            [
                "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
                "-NoExit",
                "-Command",
                f". '{activate}'",
            ],
            str(tmp_path),
        )
    ]
    assert "Opened a new PowerShell window" in capsys.readouterr().out


def test_activate_is_rejected_outside_windows(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "platform", "linux")

    assert cli._open_activated_shell() == 2
    assert "Windows only" in capsys.readouterr().err


def test_activate_flag_dispatches_before_project_analysis(monkeypatch):
    monkeypatch.setattr(cli, "_open_activated_shell", lambda: 0)

    assert cli.main(["--activate"]) == 0
