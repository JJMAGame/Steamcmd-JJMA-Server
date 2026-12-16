$ErrorActionPreference = 'SilentlyContinue'

$root = $PSScriptRoot
$log = Join-Path $root 'garrysmod\console.log'
$out = Join-Path $root 'conectar.txt'
$cfg = Join-Path $root 'garrysmod\cfg\server.cfg'

$pass = ''
if (Test-Path -LiteralPath $cfg) {
    $raw = Get-Content -Raw -LiteralPath $cfg
    if ($raw -match '(?m)^\s*sv_password\s+"([^"]*)"') { $pass = $Matches[1] }
    elseif ($raw -match '(?m)^\s*sv_password\s+(\S+)') { $pass = $Matches[1] }
}
$prefix = if ($pass -ne '') { 'password "' + $pass + '"; ' } else { '' }

$deadline = (Get-Date).AddMinutes(10)
while ((Get-Date) -lt $deadline) {
    if (Test-Path -LiteralPath $log) {
        $content = Get-Content -Raw -LiteralPath $log
        if ($content -match 'connect p2p:(\d+)(?:`|\r|\n)') {
            $line = $prefix + 'connect p2p:' + $Matches[1]
            [System.IO.File]::WriteAllText($out, $line + [Environment]::NewLine, [System.Text.Encoding]::ASCII)
            & (Join-Path $PSScriptRoot 'p2p_popup.ps1') -Line $line
            break
        }
    }
    Start-Sleep -Milliseconds 500
}
