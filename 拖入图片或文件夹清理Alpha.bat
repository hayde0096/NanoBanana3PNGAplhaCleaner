@echo off
chcp 65001 >nul

if "%~1"=="" (
    echo 请直接把图片文件或文件夹拖到本脚本图标上！
    pause
    exit /b 1
)

REM 如需直接覆盖原图，请在下面这行末尾加上 --inplace
python "%~dp0scripts\clean_alpha.py" %*

echo.
pause
