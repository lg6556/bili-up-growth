@echo off
REM ============================================================
REM  一键上传到 GitHub —— 让云端每天自动采集500条
REM  使用：右键以管理员身份运行（或直接双击）
REM ============================================================

chcp 65001 >nul
cd /d "%~dp0"

echo.
echo  ============================================
echo   B站平台一键上传 GitHub
echo  ============================================
echo.

REM 检查 git 是否安装
git --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 没检测到 git，请先去 https://git-scm.com 下载安装
    pause
    exit /b 1
)

REM 第一次运行：init + commit
if not exist ".git" (
    echo [1/4] 初始化 Git 仓库...
    git init
    git add .
    git commit -m "init: B站UP主成长数据分析平台"
    echo.
)

REM 配置用户名（如果没配过）
git config user.name >nul 2>&1
if errorlevel 1 (
    set /p GIT_NAME="请输入你的 GitHub 用户名（英文）: "
    git config user.name "%GIT_NAME%"
    git config user.email "%GIT_NAME%@users.noreply.github.com"
    echo.
)

REM 检查 remote
git remote get-url origin >nul 2>&1
if errorlevel 1 (
    echo.
    echo  ============================================
    echo   请先在 GitHub 上创建一个仓库！
    echo  ============================================
    echo.
    echo  1. 打开浏览器访问: https://github.com/new
    echo  2. Repository name 随便填（比如 bili-up-growth）
    echo  3. 不要勾任何 Initialize 选项
    echo  4. 点 Create repository
    echo  5. 复制仓库地址（HTTPS 那个）
    echo.
    set /p REPO_URL="请粘贴你的 GitHub 仓库地址: "
    git remote add origin %REPO_URL%
    echo.
)

REM 推送！
echo [推送] 上传到 GitHub...
git branch -M main
git push -u origin main --force

if errorlevel 1 (
    echo.
    echo  [提示] 如果报密码/权限错误，请到:
    echo   https://github.com/settings/tokens/new
    echo   生成一个 Personal Access Token (勾 repo 权限)
    echo   然后再次运行本脚本，密码位置粘贴 Token
    pause
    exit /b 1
)

echo.
echo  ============================================
echo   [成功] 已上传到 GitHub！
echo  ============================================
echo.
echo  接下来：
echo  1. 浏览器打开你的 GitHub 仓库页面
echo  2. 点上方 Actions 标签
echo  3. 点绿色按钮 "I understand my workflows..."
echo  4. 手动触发一次验证：Actions → Run workflow
echo.
echo  之后每天早上 08:00 自动采集 500 条！
echo.
pause
