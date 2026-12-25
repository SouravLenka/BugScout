# BugScout one-command updater and global command configurator for Windows PowerShell.
# Uses the existing editable install; package installation runs only when pyproject.toml changes.
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Split-Path -Parent $MyInvocation.MyCommand.Path)).Path
Set-Location $repoRoot

function Test-PathEntryNormalized {
    param(
        [string[]]$Entries,
        [string]$Target
    )
    $normalizedTarget = $Target.Trim().TrimEnd("\").ToLowerInvariant()
    foreach ($entry in $Entries) {
        if ($entry -and ($entry.Trim().TrimEnd("\").ToLowerInvariant() -eq $normalizedTarget)) {
            return $true
        }
    }
    return $false
}

function Send-EnvironmentChangeBroadcast {
    try {
        if (-not ("BugScout.NativeMethods" -as [type])) {
            Add-Type -Namespace "BugScout" -Name "NativeMethods" -MemberDefinition @"
[System.Runtime.InteropServices.DllImport("user32.dll", SetLastError = true, CharSet = System.Runtime.InteropServices.CharSet.Auto)]
public static extern System.IntPtr SendMessageTimeout(
    System.IntPtr hWnd, uint Msg, System.UIntPtr wParam, string lParam,
    uint fuFlags, uint uTimeout, out System.UIntPtr lpdwResult);
"@
        }
        $result = [System.UIntPtr]::Zero
        [void][BugScout.NativeMethods]::SendMessageTimeout(
            [IntPtr]0xffff, 0x001A, [UIntPtr]::Zero, "Environment", 0x0002, 2000, [ref]$result
        )
    } catch {
        # Best-effort broadcast; new processes launched from Windows will still read HKCU\Environment.
    }
}

# 1. Safe Git synchronization
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "Git is not available on PATH."
}

$currentBranch = (git rev-parse --abbrev-ref HEAD).Trim()
if ($LASTEXITCODE -ne 0) { throw "Could not determine current Git branch." }

git fetch origin
if ($LASTEXITCODE -ne 0) { throw "Git fetch failed. Check network access and repository state." }

$dirty = git status --porcelain
if ($LASTEXITCODE -ne 0) { throw "Could not inspect Git working tree." }

if ($currentBranch -ne "main") {
    if ($dirty) {
        throw "Current branch is '$currentBranch' with uncommitted changes. Commit or stash your work before switching to 'main'."
    }
    git checkout main
    if ($LASTEXITCODE -ne 0) { throw "Could not switch to 'main'." }
}

$divergence = (git rev-list --left-right --count main...origin/main).Trim()
if ($LASTEXITCODE -ne 0) { throw "Could not compare 'main' with 'origin/main'." }

$counts = $divergence -split "\s+"
$aheadCount = [int]$counts[0]
$behindCount = [int]$counts[1]

if ($behindCount -gt 0) {
    if ($dirty) {
        throw "Remote 'origin/main' has $behindCount new commit(s), and you have uncommitted local changes. Commit or stash them before pulling."
    }
    if ($aheadCount -eq 0) {
        git pull --ff-only origin main
        if ($LASTEXITCODE -ne 0) { throw "Fast-forward pull from origin/main failed." }
    } else {
        Write-Host "Local 'main' is ahead by $aheadCount commit(s) and behind by $behindCount; merging origin/main while preserving local commits..." -ForegroundColor Yellow
        git merge --no-edit origin/main
        if ($LASTEXITCODE -ne 0) { throw "Git merge encountered conflicts. Resolve them manually without discarding local commits, then re-run update.ps1." }
    }
} elseif ($aheadCount -gt 0) {
    Write-Host "Git branch 'main' already includes origin/main (ahead by $aheadCount local commit(s))." -ForegroundColor Green
} else {
    Write-Host "Git branch 'main' is up to date with origin/main." -ForegroundColor Green
}

# 2. Virtual environment & dependencies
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

$bugscoutScripts = [System.IO.Path]::GetFullPath((Join-Path $repoRoot ".venv\Scripts")).TrimEnd("\")
$bugscoutExe = Join-Path $bugscoutScripts "bugscout.exe"
if (-not (Test-Path $bugscoutExe)) {
    Write-Host "bugscout.exe not found; repairing editable entry point..." -ForegroundColor Yellow
    & $venvPython -m pip install --no-deps -e .
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $bugscoutExe)) {
        throw "Verification failed: bugscout.exe was not found at '$bugscoutExe'."
    }
}

Write-Host "BugScout is up to date." -ForegroundColor Green

# 3. Current PowerShell session PATH (idempotent)
$processEntries = @($env:Path -split ";" | Where-Object { $_ -and $_.Trim() })
if (-not (Test-PathEntryNormalized -Entries $processEntries -Target $bugscoutScripts)) {
    $env:Path = "$bugscoutScripts;$env:Path"
}

# 4. Persistent user PATH registration with PowerShell profile fallback (idempotent, no admin required)
$pathConfigured = $false
try {
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $userPathEntries = @($userPath -split ";" | Where-Object { $_ -and $_.Trim() })
    if (-not (Test-PathEntryNormalized -Entries $userPathEntries -Target $bugscoutScripts)) {
        $newUserPath = (@($userPathEntries) + $bugscoutScripts) -join ";"
        [Environment]::SetEnvironmentVariable("Path", $newUserPath, "User")
        $verifyUserPath = [Environment]::GetEnvironmentVariable("Path", "User")
        $verifyEntries = @($verifyUserPath -split ";" | Where-Object { $_ -and $_.Trim() })
        if (-not (Test-PathEntryNormalized -Entries $verifyEntries -Target $bugscoutScripts)) {
            throw "User PATH read-back verification failed."
        }
        Send-EnvironmentChangeBroadcast
        Write-Host "Added BugScout to your user PATH: $bugscoutScripts" -ForegroundColor Green
    } else {
        Send-EnvironmentChangeBroadcast
        Write-Host "BugScout is already registered in your user PATH: $bugscoutScripts" -ForegroundColor Green
    }
    $pathConfigured = $true
} catch {
    Write-Warning "Could not update persistent user PATH ($($_.Exception.Message)). Trying PowerShell profile fallback..."
}

$profileConfigured = $false
if (-not $pathConfigured) {
    try {
        $profilePath = $PROFILE.CurrentUserAllHosts
        $profileDirectory = Split-Path -Parent $profilePath
        if (-not (Test-Path $profileDirectory)) {
            New-Item -ItemType Directory -Path $profileDirectory -Force | Out-Null
        }
        $escapedExe = $bugscoutExe.Replace("'", "''")
        $block = "# BUGSCOUT_GLOBAL_COMMAND_START`nfunction global:bugscout { & '$escapedExe' @args }`n# BUGSCOUT_GLOBAL_COMMAND_END"
        $existing = if (Test-Path $profilePath) { Get-Content $profilePath -Raw } else { "" }
        if ($existing -match "(?s)# BUGSCOUT_GLOBAL_COMMAND_START.*?# BUGSCOUT_GLOBAL_COMMAND_END") {
            $updated = [regex]::Replace($existing, "(?s)# BUGSCOUT_GLOBAL_COMMAND_START.*?# BUGSCOUT_GLOBAL_COMMAND_END", $block)
            Set-Content -Path $profilePath -Value $updated -Encoding UTF8
        } elseif ($existing -notmatch "BUGSCOUT_GLOBAL_COMMAND") {
            Add-Content -Path $profilePath -Value "`n$block`n" -Encoding UTF8
        }
        $profileConfigured = $true
        Write-Host "Added the bugscout function to your PowerShell profile: $profilePath" -ForegroundColor Green
        if ((Get-ExecutionPolicy) -eq "Restricted") {
            Write-Warning "PowerShell ExecutionPolicy is 'Restricted', so profile scripts will not auto-load unless you enable RemoteSigned for CurrentUser: Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned"
        }
    } catch {
        Write-Warning "Could not update the PowerShell profile either ($($_.Exception.Message)). Use the full executable path: $bugscoutExe"
    }
}

# 5. Verify command resolution in the current session
$resolvedCmd = Get-Command bugscout -ErrorAction SilentlyContinue
if (-not $resolvedCmd) {
    throw "Verification failed: 'bugscout' is still not resolvable in the current PowerShell session."
}
if ($resolvedCmd.CommandType -eq "Application" -and ($resolvedCmd.Source.TrimEnd("\").ToLowerInvariant() -ne $bugscoutExe.ToLowerInvariant())) {
    Write-Warning "Another 'bugscout' executable takes precedence on PATH: $($resolvedCmd.Source). Expected: $bugscoutExe"
} else {
    Write-Host "Verified 'bugscout' resolves to: $($resolvedCmd.Source)" -ForegroundColor Green
}

Write-Host ""
if ($pathConfigured) {
    Write-Host "Note: If you ran update.ps1 from an existing PowerShell or IDE terminal, open a NEW PowerShell window (or restart your IDE/terminal) for the updated user PATH to take effect there." -ForegroundColor Cyan
    Write-Host "In the current window, refresh PATH immediately with:" -ForegroundColor Gray
    Write-Host '  $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")' -ForegroundColor Gray
} elseif ($profileConfigured) {
    Write-Host "Note: Open a new PowerShell window to load the updated PowerShell profile." -ForegroundColor Cyan
}

Write-Host ""
Write-Host "Quick start:" -ForegroundColor Cyan
Write-Host "  bugscout --help"
Write-Host "  bugscout --activate"
Write-Host "  & `"$bugscoutExe`" `"C:\path\to\your\web-app`" --launch --url http://127.0.0.1:5173"
