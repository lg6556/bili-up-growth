@echo off
REM ============================================================
REM  B站UP主成长数据分析平台 —— 每日采集 500 条真实快照
REM  双击运行 或 被 Windows 任务计划程序调用
REM ============================================================

chcp 65001 >nul
cd /d "%~dp0"

if not exist logs mkdir logs

echo.
echo  ===== B站UP主平台 每日采集开始 =====
echo  时间: %date% %time%
echo.

REM 运行每日采集（发现新 UID + 对已有 UID 采快照，直到 500 条）
python -u main.py daily 500 >> logs\collect_%date:~0,4%%date:~5,2%%date:~8,2%.log 2>&1

echo.
echo  ===== 采集结束 %time% =====
echo.

pause
