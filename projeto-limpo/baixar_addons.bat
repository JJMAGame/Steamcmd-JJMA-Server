@echo off
cd /d "%~dp0"
title GMod - Baixar/Atualizar addons
rem Opcoes usadas pela interface grafica:
rem   /sem-pausa = nao espera tecla no final
rem   /limpar    = depois do download, apaga do cache os addons que sairam da colecao
set "PAUSAR=1"
set "LIMPAR="
set "BASE_DIR=%~dp0"
set "DOWNLOAD_LOG=%BASE_DIR%garrysmod\data\workshop_download_last.log"
:parse_args
if "%~1"=="" goto args_ok
if /I "%~1"=="/sem-pausa" set "PAUSAR="
if /I "%~1"=="/limpar" set "LIMPAR=1"
shift
goto parse_args
:args_ok
echo Baixando/atualizando a colecao de addons...
echo Mantenha esta janela aberta ate o termino.
if not exist "%BASE_DIR%garrysmod\data" mkdir "%BASE_DIR%garrysmod\data"
if exist "%DOWNLOAD_LOG%" del /q "%DOWNLOAD_LOG%"
srcds_console.exe -console -allowquit -game garrysmod +host_workshop_collection 3856406780 +quit > "%DOWNLOAD_LOG%" 2>&1
set "DOWNLOAD_RC=%ERRORLEVEL%"
type "%DOWNLOAD_LOG%"
if not "%DOWNLOAD_RC%"=="0" (
    echo.
    echo Falha ao baixar/atualizar os addons. Nada foi removido ou sincronizado.
    if defined PAUSAR pause
    exit /b 1
)
where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo Python nao encontrado no PATH. A limpeza e a sincronizacao nao foram executadas.
    if defined PAUSAR pause
    exit /b 1
)
if defined LIMPAR (
    echo.
    echo Removendo do cache os addons que nao estao mais na colecao...
    python "%BASE_DIR%limpar_addons_ausentes.py" --log "%DOWNLOAD_LOG%"
    if errorlevel 1 (
        echo.
        echo Falha ao limpar addons ausentes. A sincronizacao foi interrompida.
        if defined PAUSAR pause
        exit /b 1
    )
)
echo.
echo Sincronizando mapas e gamemodes para a GUI...
python "%BASE_DIR%sincronizar_gui.py"
if errorlevel 1 (
    echo.
    echo Falha ao sincronizar a lista da GUI. Veja as mensagens acima.
    if defined PAUSAR pause
    exit /b 1
)
echo.
if defined LIMPAR (
    echo Download/atualizacao, limpeza e sincronizacao da GUI concluidos.
) else (
    echo Download/atualizacao e sincronizacao da GUI concluidos.
)
if defined PAUSAR pause
exit /b 0
