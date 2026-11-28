<#
Weekly snapshot collection, then a local publication run. Run by hand.
Registering it as a scheduled task needs the user's authorization; this script
never registers anything.

    powershell -NoProfile -File backend\scripts\run_weekly_collect.ps1            # collect, then publish locally
    powershell -NoProfile -File backend\scripts\run_weekly_collect.ps1 -Check     # no network: verify setup only

-Check verifies archived checksums, runs the pipeline as a dry run and lists the
retention report. No database access, no credentials.
Exit codes: 0 done; 1 a step failed; 2 quality gate failed; 3 another run active.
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

function Invoke-Step([string]$Name, [string[]]$Arguments) {
    "== $Name  $(Get-Date -Format o)" | Tee-Object -FilePath $log -Append | Write-Host
    # A native program writing to stderr must not stop the script; its exit code decides.
    $previous = $ErrorActionPreference
    $script:ErrorActionPreference = 'Continue'
    & $python @Arguments 2>&1 | ForEach-Object { "$_" } | Add-Content -Path $log -Encoding utf8
    $code = $LASTEXITCODE
    $script:ErrorActionPreference = $previous
    "== $Name exit $code" | Tee-Object -FilePath $log -Append | Write-Host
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
    if ($SkipPublish) { exit $collected }
    # Publish from whatever verified versions are held, even if one source failed.
    $published = Invoke-Step 'local publication' @('-m', 'backend.pipeline.run', '--local-only', '--trigger', 'manual')
    if ($published -ne 0) { exit $published }
    exit $collected
}
finally { Pop-Location }
