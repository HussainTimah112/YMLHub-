@echo off
echo ========================================
echo Starting YML-Hub Development Server
echo ========================================
echo.

REM Change to the script's directory
cd /d "%~dp0"

REM Check if virtual environment exists
if not exist "env\" (
    echo [ERROR] Virtual environment not found!
    echo Please make sure the 'env' folder exists.
    echo.
    pause
    exit /b 1
)

REM Activate virtual environment
echo [1/3] Activating virtual environment...
call env\Scripts\activate.bat
if errorlevel 1 (
    echo [ERROR] Failed to activate virtual environment!
    pause
    exit /b 1
)
echo [OK] Virtual environment activated
echo.

REM Check if manage.py exists
if not exist "manage.py" (
    echo [ERROR] manage.py not found!
    echo Please make sure you're in the correct directory.
    pause
    exit /b 1
)

REM Run migrations (if needed)
echo [2/3] Running database migrations...
python manage.py migrate
if errorlevel 1 (
    echo [WARNING] Migrations may have failed. Continuing anyway...
    echo.
)

REM Start the server
echo [3/3] Starting development server...
echo.
echo ========================================
echo   Server starting at http://127.0.0.1:8000/
echo   Press Ctrl+C to stop the server
echo ========================================
echo.

python manage.py runserver

REM If server stops, keep window open
echo.
echo Server stopped.
pause

