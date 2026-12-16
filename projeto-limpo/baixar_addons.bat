@echo off
cd /d "%~dp0"
title GMod - Baixar/Atualizar addons
rem /sem-pausa e usado pela interface grafica (nao espera tecla no final).
set "PAUSAR=1"
if /I "%~1"=="/sem-pausa" set "PAUSAR="
echo Baixando/atualizando a colecao de addons...
echo Mantenha esta janela aberta ate o termino.
srcds_console.exe -console -allowquit -game garrysmod +host_workshop_collection 3856406780 +quit
echo.
echo Sincronizando mapas e gamemodes para a GUI...
where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo Python nao encontrado no PATH. A GUI nao foi sincronizada.
    if defined PAUSAR pause
    exit /b 1
)
python "%~dp0sincronizar_gui.py"
if errorlevel 1 (
    echo.
    echo Falha ao sincronizar a lista da GUI. Veja as mensagens acima.
    if defined PAUSAR pause
    exit /b 1
)
echo.
echo Download/atualizacao e sincronizacao da GUI concluidos.
if defined PAUSAR pause
exit /b 0
