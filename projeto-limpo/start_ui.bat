@echo off
cd /d "%~dp0"
rem Interface: mapa, gamemode, maxplayers e Workshop ID vem de platform\config\Server.vdf
if exist "garrysmod\console.log" del /q "garrysmod\console.log"
if exist "conectar.txt" del /q "conectar.txt"
start "" powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0p2p_watcher.ps1"
start "" "%~dp0srcds.exe" -game garrysmod -p2p -condebug
