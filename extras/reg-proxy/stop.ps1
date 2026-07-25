# Stop isolated register-only mihomo only (never touches Clash Verge)

$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $Root "mihomo.pid"

function Stop-ByPid([int]$ProcessId) {
    $p = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if (-not $p) {
        Write-Host "[reg-proxy] pid $ProcessId not running"
        return
    }
    # Safety: only kill our isolated binary path / name
    $path = $p.Path
    if ($p.ProcessName -notmatch "mihomo|verge-mihomo") {
        Write-Host "[reg-proxy] refuse to kill non-mihomo process: $($p.ProcessName) ($ProcessId)"
        return
    }
    # Do not kill Clash Verge's main instance if somehow same binary:
    # only kill if command line contains reg-proxy path or listening on 19097.
    $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId").CommandLine
    if ($cmd -and ($cmd -notmatch "reg-proxy")) {
        Write-Host "[reg-proxy] refuse to kill process without reg-proxy in cmdline:"
        Write-Host "  $cmd"
        Write-Host "  (this protects your Clash Verge instance)"
        return
    }
    Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
    Write-Host "[reg-proxy] stopped pid=$ProcessId"
}

if (Test-Path $PidFile) {
    $raw = (Get-Content $PidFile -Raw).Trim()
    if ($raw -match "^\d+$") {
        Stop-ByPid ([int]$raw)
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
} else {
    # Fallback: find listeners on isolated ports only
    $conns = Get-NetTCPConnection -LocalPort 17987,17988,19097 -State Listen -ErrorAction SilentlyContinue
    $pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
    if (-not $pids) {
        Write-Host "[reg-proxy] nothing listening on 17987/17988/19097"
        exit 0
    }
    foreach ($pid in $pids) {
        Stop-ByPid ([int]$pid)
    }
}

Write-Host "[reg-proxy] done. Clash Verge left alone."
