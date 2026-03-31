@echo off
echo ============================================
echo   AI Workbench 启动脚本
echo ============================================
echo.

:: 检查 Python
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [错误] 未找到 Python，请先安装 Python 3.10+
    pause
    exit /b 1
)

:: 检查 Node.js
where node >nul 2>nul
if %errorlevel% neq 0 (
    echo [错误] 未找到 Node.js，请先安装 Node.js 18+
    pause
    exit /b 1
)

echo [1/4] 安装后端依赖...
cd backend
pip install -r requirements.txt --quiet
cd ..

echo [2/4] 安装前端依赖...
cd frontend
if not exist node_modules (
    npm install
)
cd ..

echo [3/4] 启动后端服务...
start "AI Workbench - Backend" cmd /k "cd backend && python main.py"

echo [4/4] 启动前端服务...
timeout /t 3 /nobreak >nul
start "AI Workbench - Frontend" cmd /k "cd frontend && npm run dev"

echo.
echo ============================================
echo   启动完成！
echo   前端: http://localhost:5173
echo   后端: http://localhost:8765
echo   API 文档: http://localhost:8765/docs
echo ============================================
echo.

:: 打开浏览器
timeout /t 2 /nobreak >nul
start http://localhost:5173
