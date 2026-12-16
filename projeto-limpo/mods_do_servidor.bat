@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo Python nao encontrado no PATH. Instale o Python para abrir a lista de mods.
    pause
    exit /b 1
)
python -B -c "import tkinter" >nul 2>nul
if errorlevel 1 (
    echo O Python instalado nao tem Tkinter. Instale o Python com suporte a Tkinter.
    pause
    exit /b 1
)
set "PYRUN=pythonw"
where pythonw >nul 2>nul
if errorlevel 1 set "PYRUN=python"
start "" %PYRUN% -B "%~dp0mods_gui.py"
