param(
    [string]$PiHost = "",
    [string]$RemoteDir = "",
    [switch]$Restart
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

# Load optional gitignored local overrides from deploy.local.json
$localConfigPath = Join-Path $ProjectRoot "deploy.local.json"
if (Test-Path $localConfigPath) {
    $localCfg = Get-Content $localConfigPath -Raw | ConvertFrom-Json
    if (-not $PiHost -and $localCfg.PiHost) { $PiHost = $localCfg.PiHost }
    if (-not $RemoteDir -and $localCfg.RemoteDir) { $RemoteDir = $localCfg.RemoteDir }
}

if (-not $PiHost) { $PiHost = "pi@raspberrypi.local" }
if (-not $RemoteDir) { $RemoteDir = '$HOME/rasp-display' }

$remoteCmd = "mkdir -p $RemoteDir && tar -xf - -C $RemoteDir && sed -i 's/\r$//' $RemoteDir/pi/install.sh $RemoteDir/pi/kiosk.sh $RemoteDir/pi/rasp-display.service $RemoteDir/pi/rasp-display-kiosk.desktop && chmod +x $RemoteDir/pi/install.sh $RemoteDir/pi/kiosk.sh"
if ($Restart) {
    $remoteCmd += " && sudo systemctl restart rasp-display.service && sudo systemctl status rasp-display.service --no-pager -n 5"
}

Write-Host "==> Deploying to ${PiHost}:${RemoteDir} (single SSH stream)..." -ForegroundColor Cyan
$pipeCmd = "tar -C `"$ProjectRoot`" --exclude=__pycache__ --exclude=*.pyc -cf - requirements.txt pyproject.toml config.example.json backend frontend pi | ssh -F NUL $PiHost `"$remoteCmd`""
cmd /c $pipeCmd
if ($LASTEXITCODE -ne 0) {
    throw "Deploy failed with exit code $LASTEXITCODE"
}

if (-not $Restart) {
    Write-Host ""
    Write-Host "Deploy complete!" -ForegroundColor Green
    Write-Host "  First time on the Pi?  ssh -t -F NUL $PiHost `"bash $RemoteDir/pi/install.sh`""
    Write-Host "  Restart service too?   .\deploy.ps1 -Restart"
}
