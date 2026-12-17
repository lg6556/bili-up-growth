@echo off
REM ============================================================
REM  一键注册 Windows 计划任务 —— 每天 08:00 自动采集 500 条
REM  需要以管理员身份运行（或用户权限够）
REM ============================================================

chcp 65001 >nul
cd /d "%~dp0"

set TASK_NAME=BiliUP_DailyCollect
set SCRIPT=%cd%\auto_collect.bat

echo.
echo  ============================================
echo   注册每日采集计划任务
echo   任务名: %TASK_NAME%
echo   时间  : 每天 08:00
echo   脚本  : %SCRIPT%
echo  ============================================
echo.

REM 先删旧任务（如果有）
schtasks /Delete /TN "%TASK_NAME%" /F >nul 2>&1

REM 创建新任务
schtasks /Create /TN "%TASK_NAME%" /TR "\"%SCRIPT%\"" /SC DAILY /ST 08:00 /RL HIGHEST /F

if %ERRORLEVEL% EQU 0 (
    echo.
    echo  [成功] 任务已注册！
    echo.
    echo  查看任务: schtasks /Query /TN "%TASK_NAME%"
    echo  手动运行: schtasks /Run /TN "%TASK_NAME%"
    echo  删除任务: schtasks /Delete /TN "%TASK_NAME%" /F
    echo.
) else (
    echo.
    echo  [失败] 注册任务出错。请以管理员身份右键运行本脚本。
    echo.
)

pause
