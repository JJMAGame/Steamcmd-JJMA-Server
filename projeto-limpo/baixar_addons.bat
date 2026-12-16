@echo off
cd /d "%~dp0"
title GMod - Baixar/Atualizar addons
echo Baixando/atualizando a colecao de addons...
echo Mantenha esta janela aberta ate o termino.
srcds_console.exe -console -allowquit -game garrysmod +host_workshop_collection 3856406780 +quit
echo.
echo Sincronizando mapas e gamemodes para a GUI...
where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo Python nao encontrado no PATH. A GUI nao foi sincronizada.
    pause
    exit /b 1
)
python "%~dp0sincronizar_gui.py"
if errorlevel 1 (
    echo.
    echo Falha ao sincronizar a lista da GUI. Veja as mensagens acima.
    pause
    exit /b 1
)
echo.
echo Download/atualizacao e sincronizacao da GUI concluidos.
pause
