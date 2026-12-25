from bugscout import cli


def test_activate_opens_new_powershell_with_virtualenv(monkeypatch, tmp_path, capsys):
    venv = tmp_path / ".venv"
    scripts = venv / "Scripts"
    scripts.mkdir(parents=True)
    activate = scripts / "Activate.ps1"
    activate.write_text("# test activation script", encoding="utf-8")

    calls = []
    monkeypatch.setenv("WT_SESSION", "test-session")
    monkeypatch.setenv("WT_PROFILE_ID", "test-profile")
    monkeypatch.setattr(cli.sys, "platform", "win32")
    monkeypatch.setattr(cli.sys, "prefix", str(venv))
    monkeypatch.setattr(cli.shutil, "which", lambda name: "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")
    monkeypatch.setattr(
        cli.subprocess,
        "Popen",
        lambda args, cwd, env, creationflags: calls.append((args, cwd, env, creationflags)),
    )

    assert cli._open_activated_shell() == 0
    assert calls == [
        (
            [
                "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
                "-NoExit",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                f". '{activate.resolve()}'",
            ],
            str(tmp_path.resolve()),
            {key: value for key, value in cli.os.environ.items() if key not in {"WT_SESSION", "WT_PROFILE_ID"}},
            getattr(cli.subprocess, "CREATE_NEW_CONSOLE", 0x00000010),
        )
    ]
    assert "Opened a new PowerShell window" in capsys.readouterr().out


def test_activate_supports_spaces_and_quotes_in_venv_path(monkeypatch, tmp_path):
    project_dir = tmp_path / "BugScout's Space Dir"
    venv = project_dir / ".venv"
    scripts = venv / "Scripts"
    scripts.mkdir(parents=True)
    activate = scripts / "Activate.ps1"
    activate.write_text("# test activation script", encoding="utf-8")

    calls = []
    monkeypatch.setattr(cli.sys, "platform", "win32")
    monkeypatch.setattr(cli.sys, "prefix", str(venv))
    monkeypatch.setattr(cli.shutil, "which", lambda name: "powershell.exe")
    monkeypatch.setattr(
        cli.subprocess,
        "Popen",
        lambda args, cwd, env, creationflags: calls.append((args, cwd)),
    )

    assert cli._open_activated_shell() == 0
    escaped_activate = str(activate.resolve()).replace("'", "''")
    assert calls == [(
        [
            "powershell.exe",
            "-NoExit",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            f". '{escaped_activate}'",
        ],
        str(project_dir.resolve()),
    )]


def test_activate_is_rejected_outside_windows(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "platform", "linux")

    assert cli._open_activated_shell() == 2
    assert "Windows only" in capsys.readouterr().err


def test_activate_flag_dispatches_before_project_analysis(monkeypatch):
    monkeypatch.setattr(cli, "_open_activated_shell", lambda: 0)

    assert cli.main(["--activate"]) == 0
