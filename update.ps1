# BugScout one-command updater for Windows PowerShell.
# Uses the existing editable install; package installation runs only when pyproject.toml changes.
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repoRoot

git pull --ff-only
if ($LASTEXITCODE -ne 0) { throw "Git update failed. Resolve your Git state before updating." }

$venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating BugScout virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create .venv." }
    $venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
}

$hashFile = Join-Path $repoRoot ".venv\.bugscout-deps.sha256"
$currentHash = (Get-FileHash (Join-Path $repoRoot "pyproject.toml") -Algorithm SHA256).Hash
$installedHash = if (Test-Path $hashFile) { (Get-Content $hashFile -Raw).Trim() } else { "" }

if (-not $installedHash) {
    # Adopt an already-working environment on the first updater run instead of reinstalling it.
    & $venvPython -c "import bugscout, playwright, pytest, ruff" 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Existing BugScout environment detected; recording dependency state without reinstalling." -ForegroundColor Green
        Set-Content -Path $hashFile -Value $currentHash -NoNewline
        $installedHash = $currentHash
    }
}

if ($currentHash -ne $installedHash) {
    Write-Host "Dependency configuration changed; syncing packages once..." -ForegroundColor Yellow
    & $venvPython -m pip install -e ".[dev,browser]"
    if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
    & $venvPython -m playwright install chromium
    if ($LASTEXITCODE -ne 0) { throw "Playwright Chromium installation failed." }
    Set-Content -Path $hashFile -Value $currentHash -NoNewline
} else {
    Write-Host "Dependencies are already synchronized; skipping pip install." -ForegroundColor Green
}

Write-Host "BugScout is up to date." -ForegroundColor Green
$bugscoutScripts = Join-Path $repoRoot ".venv\Scripts"

# Make the short command available in every new PowerShell window without
# requiring manual virtual-environment activation.
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
$userPathEntries = @($userPath -split ";" | Where-Object { $_ })
if ($userPathEntries -notcontains $bugscoutScripts) {
    $newUserPath = (@($userPathEntries) + $bugscoutScripts) -join ";"
    [Environment]::SetEnvironmentVariable("Path", $newUserPath, "User")
    Write-Host "Added BugScout to your user PATH." -ForegroundColor Green
}
if (($env:Path -split ";") -notcontains $bugscoutScripts) {
    $env:Path = "$bugscoutScripts;$env:Path"
}
$bugscoutExe = Join-Path $bugscoutScripts "bugscout.exe"
Write-Host ""
Write-Host "Quick start:" -ForegroundColor Cyan
Write-Host "  & `"$bugscoutExe`" --help"
Write-Host "  & `"$bugscoutExe`" `"C:\path\to\your\web-app`" --launch --url http://127.0.0.1:5173"
Write-Host ""
Write-Host "Optional: activate this environment to use the short 'bugscout' command:"
Write-Host "  .\.venv\Scripts\Activate.ps1"
