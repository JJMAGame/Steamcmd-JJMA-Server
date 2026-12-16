@echo off
cd /d "%~dp0"
title GMod Playtest - Console
if exist "garrysmod\console.log" del /q "garrysmod\console.log"
if exist "conectar.txt" del /q "conectar.txt"
start "" powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0p2p_watcher.ps1"
srcds_console.exe -console -game garrysmod +maxplayers 8 +host_workshop_collection 3856406780 +gamemode teraphobia +map has_brutalism1 -p2p -condebug
echo.
echo Servidor encerrado.
pause
