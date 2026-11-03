param([int]$Port = 8080)
$ErrorActionPreference = 'Stop'
$oracleKey = Join-Path $PSScriptRoot 'backend\secrets\oracle-deploy.key'
$oracleHosts = Join-Path $PSScriptRoot '.verification\oracle-known-hosts'
if (!(Test-Path -LiteralPath $oracleKey)) { throw 'Oracle deployment key is missing.' }
Write-Host "Oracle dashboard: http://localhost:$Port"
Write-Host 'Keep this tunnel open for dashboard access. Server alerts continue after it closes.'
& ssh -N -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$oracleHosts" -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -L "127.0.0.1:${Port}:127.0.0.1:8000" -i $oracleKey ubuntu@129.225.81.114
