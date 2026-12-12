@echo off
title Winter Lens - Publicar no GitHub
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "URL=https://github.com/AlexWintersky/WinterLens.git"
set "WORK=.publish\repo"
set "FILES=README.md README.pt-BR.md winterlens.py test_lens.py icon.py lens.ico panel.png compilar.cmd requirements.txt requirements-build.txt upload_github.bat .gitignore WinterLens.exe"
where git >nul 2>&1 || (echo Instale o Git para Windows. & goto fail)
for %%F in (%FILES% LICENSE) do if not exist "%%F" (echo Falta %%F & goto fail)
echo Winter Lens - AlexWintersky/WinterLens
echo Se o GitHub abrir no navegador, entre na sua conta e volte a esta janela.
echo [1/3] Verificando acesso a %URL% ...
if not exist "%WORK%\.git" (
    git clone --single-branch "%URL%" "%WORK%" || goto fail
)
set "CHECKURL="
for /f "delims=" %%U in ('git -C "%WORK%" remote get-url origin') do set "CHECKURL=%%U"
if not "%CHECKURL%"=="%URL%" goto fail
set "CHECKURL="
for /f "delims=" %%U in ('git -C "%WORK%" remote get-url --push origin') do set "CHECKURL=%%U"
if not "%CHECKURL%"=="%URL%" goto fail
git -C "%WORK%" rev-parse --verify HEAD >nul 2>&1
if not errorlevel 1 (
    git -C "%WORK%" fetch origin || goto fail
    git -C "%WORK%" rev-parse --verify "@{u}" >nul 2>&1
    if not errorlevel 1 (
        git -C "%WORK%" merge-base --is-ancestor "@{u}" HEAD || goto changed
    )
)
echo [2/3] Preparando o codigo, a documentacao e o executavel...
for %%F in (%FILES%) do (
    copy /y /b "%%F" "%WORK%\%%F" >nul || goto fail
)
if not exist "%WORK%\LICENSE*" if not exist "%WORK%\COPYING*" (
    copy /y LICENSE "%WORK%\LICENSE" >nul || goto fail
    git -C "%WORK%" add -- LICENSE || goto fail
)
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $dir=Join-Path (Get-Location) $env:WORK; $hash=[BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes((Join-Path $dir 'WinterLens.exe')))).Replace('-','').ToLowerInvariant(); Set-Content -LiteralPath (Join-Path $dir 'SHA256SUMS.txt') -Value ($hash+'  WinterLens.exe') -Encoding ASCII" || goto fail
git -C "%WORK%" add -- %FILES% SHA256SUMS.txt || goto fail
git -C "%WORK%" diff --cached --stat || goto fail
git -C "%WORK%" diff --cached --quiet
if errorlevel 2 goto fail
if errorlevel 1 (
    git -C "%WORK%" -c user.name=AlexWintersky -c user.email=AlexWintersky@users.noreply.github.com commit -m "Update Winter Lens for Windows, documentation and portable build" || goto fail
)
echo [3/3] Enviando para o GitHub...
git -C "%WORK%" push -u origin HEAD || goto fail
git -C "%WORK%" log -1 --oneline
echo Publicacao concluida em https://github.com/AlexWintersky/WinterLens
if /i not "%~1"=="--no-pause" pause
exit /b 0
:changed
echo O GitHub tem alteracoes novas. Revise a copia em .publish\repo antes de publicar.
:fail
echo Publicacao interrompida. Leia o erro acima.
echo Se a conexao falhou, confira o acesso do Git a github.com na porta 443.
echo Se o acesso foi negado, confira se a conta tem permissao de escrita.
echo Depois de corrigir, clique novamente em upload_github.bat.
if /i not "%~1"=="--no-pause" pause
exit /b 1
