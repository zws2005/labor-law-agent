@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if defined LABOR_AGENT_PYTHON (
  "%LABOR_AGENT_PYTHON%" run.py %*
  goto :done
)

py -3 --version >nul 2>&1
if not errorlevel 1 (
  py -3 run.py %*
  goto :done
)

python --version >nul 2>&1
if not errorlevel 1 (
  python run.py %*
  goto :done
)

echo 未找到 Python。请先安装任意 Python 3，并在安装时勾选 "Add python.exe to PATH"。
echo 下载地址：https://www.python.org/downloads/
pause
exit /b 1

:done
if errorlevel 1 pause
endlocal
