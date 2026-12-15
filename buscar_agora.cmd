@echo off
chcp 65001 >nul
title Caca-Vagas - buscar agora
cd /d "%~dp0"
echo.
echo   Buscando vagas agora. Leva cerca de um minuto.
echo   O relatorio abre sozinho quando terminar.
echo.

set PY=
where python >nul 2>&1 && set PY=python
if not defined PY (where py >nul 2>&1 && set PY=py)
if not defined PY (if exist "C:\Python314\python.exe" set PY=C:\Python314\python.exe)
if not defined PY (
  echo   Python nao encontrado. Instale em python.org e tente de novo.
  pause
  exit /b 1
)

"%PY%" buscar_vagas.py --abrir
if errorlevel 1 (
  echo.
  echo   A busca falhou. A mensagem acima diz o motivo.
  pause
)
