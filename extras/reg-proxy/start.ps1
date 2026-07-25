# Start isolated register-only mihomo (does NOT touch Clash Verge)
# Ports: mixed 17987 | socks 17988 | API 19097

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Config = Join-Path $Root "config.yaml"
$PidFile = Join-Path $Root "mihomo.pid"
$LogFile = Join-Path $Root "mihomo.log"
$Mihomo = "C:\Program Files\Clash Verge\verge-mihomo.exe"

if (-not (Test-Path $Mihomo)) {
    Write-Error "mihomo not found: $Mihomo"
}

if (-not (Test-Path $Config)) {
    Write-Host "[reg-proxy] building config..."
    python (Join-Path (Split-Path $Root -Parent) "scripts\build_reg_proxy_config.py")
}

if (Test-Path $PidFile) {
    $old = Get-Content $PidFile -ErrorAction SilentlyContinue
    if ($old) {
        $p = Get-Process -Id ([int]$old) -ErrorAction SilentlyContinue
        if ($p -and $p.ProcessName -match "mihomo|verge-mihomo") {
            Write-Host "[reg-proxy] already running pid=$old"
            exit 0
        }
    }
}

# Ensure Clash Verge ports are NOT what we bind
$busy = Get-NetTCPConnection -LocalPort 17987,17988,19097 -ErrorAction SilentlyContinue |
    Where-Object { $_.State -eq "Listen" }
if ($busy) {
    Write-Host "[reg-proxy] port already in use:"
    $busy | Format-Table LocalPort, OwningProcess -AutoSize
    exit 1
}

Write-Host "[reg-proxy] starting isolated mihomo..."
Write-Host "  config: $Config"
Write-Host "  mixed : 127.0.0.1:17987"
Write-Host "  socks : 127.0.0.1:17988"
Write-Host "  API   : 127.0.0.1:19097"
Write-Host "  Clash Verge (7897/7898/9097) is left untouched."

$proc = Start-Process -FilePath $Mihomo `
    -ArgumentList @("-d", $Root, "-f", $Config) `
    -WorkingDirectory $Root `
    -RedirectStandardOutput $LogFile `
    -RedirectStandardError (Join-Path $Root "mihomo.err.log") `
    -WindowStyle Hidden `
    -PassThru

$proc.Id | Set-Content $PidFile -Encoding ascii
Start-Sleep -Seconds 1.5

if (-not (Get-Process -Id $proc.Id -ErrorAction SilentlyContinue)) {
    Write-Error "[reg-proxy] process exited immediately; see $LogFile and mihomo.err.log"
}

# Quick API probe
try {
    $headers = @{ Authorization = "Bearer reg-only-secret" }
    $r = Invoke-RestMethod -Uri "http://127.0.0.1:19097/version" -Headers $headers -TimeoutSec 5
    Write-Host "[reg-proxy] OK version=$($r.version) pid=$($proc.Id)"
} catch {
    Write-Host "[reg-proxy] started pid=$($proc.Id) but API not ready yet: $($_.Exception.Message)"
    Write-Host "  check log: $LogFile"
}
