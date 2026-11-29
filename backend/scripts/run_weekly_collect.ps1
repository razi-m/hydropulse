<#
Weekly snapshot collection, then a local publication run. Run by hand.
Registering it as a scheduled task needs the user's authorization; this script
never registers anything.

    powershell -NoProfile -File backend\scripts\run_weekly_collect.ps1            # collect, then publish locally
    powershell -NoProfile -File backend\scripts\run_weekly_collect.ps1 -Check     # no network: verify setup only

-Check verifies archived checksums, runs the pipeline as a dry run and lists the
retention report. No database access, no credentials.
Exit codes: 0 done; 1 a step failed; 2 quality gate failed; 3 another run active.
A source that fails doesn't stop publication from the held versions: the exit code is
then the publication's if it failed, otherwise the collection's. If another
collection is running, nothing is published.

Logs: ml\artifacts\logs\weekly_<time>.log; the newest 52 are kept and the user
profile path is masked.
#>
param(
    [switch]$Check,
    [switch]$SkipPublish
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$python = Join-Path $repo 'ml\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { Write-Output "Python environment not found: $python"; exit 1 }
$logDir = Join-Path $repo 'ml\artifacts\logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir ("weekly_{0}.log" -f (Get-Date -Format 'yyyyMMddTHHmmss'))
# Keep the log folder bounded: only this script's logs, 51 older ones plus this run.
Get-ChildItem -Path $logDir -Filter 'weekly_*.log' -File | Sort-Object Name -Descending |
    Select-Object -Skip 51 | Remove-Item -Force -ErrorAction SilentlyContinue
$env:PYTHONIOENCODING = 'utf-8'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

function Hide-Profile([string]$Line) {
    if (-not $env:USERPROFILE) { return $Line }
    foreach ($form in @($env:USERPROFILE.Replace('\', '\\'), $env:USERPROFILE,
                        $env:USERPROFILE.Replace('\', '/'))) {
        $Line = $Line -replace [regex]::Escape($form), '<home>'
    }
    return $Line
}

# One encoding for the whole file (Tee-Object would write UTF-16 in Windows PowerShell).
function Write-Step([string]$Line) {
    Add-Content -Path $log -Value $Line -Encoding utf8
    Write-Host $Line
}

function Invoke-Step([string]$Name, [string[]]$Arguments) {
    Write-Step "== $Name  $(Get-Date -Format o)"
    # A native program writing to stderr must not stop the script; its exit code decides.
    $previous = $ErrorActionPreference
    $script:ErrorActionPreference = 'Continue'
    & $python @Arguments 2>&1 | ForEach-Object { Hide-Profile "$_" } |
        Add-Content -Path $log -Encoding utf8
    $code = $LASTEXITCODE
    $script:ErrorActionPreference = $previous
    Write-Step "== $Name exit $code"
    return $code
}

Push-Location $repo
try {
    if ($Check) {
        $a = Invoke-Step 'verify snapshots' @('-m', 'backend.pipeline.collect', 'verify')
        $b = Invoke-Step 'retention report' @('-m', 'backend.pipeline.collect', 'retention')
        $c = Invoke-Step 'pipeline dry run' @('-m', 'backend.pipeline.run', '--local-only', '--dry-run')
        $worst = @($a, $b, $c) | Measure-Object -Maximum
        exit [int]$worst.Maximum
    }
    $collected = Invoke-Step 'weekly collection' @('-m', 'backend.pipeline.collect', 'weekly')
    if ($SkipPublish -or $collected -eq 3) { exit $collected }
    # Publish from whatever verified versions are held, even if one source failed.
    $published = Invoke-Step 'local publication' @('-m', 'backend.pipeline.run', '--local-only', '--trigger', 'manual')
    if ($published -ne 0) { exit $published }
    exit $collected
}
finally { Pop-Location }
