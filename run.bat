@echo off
cls
echo ========================================
echo      YML-Hub Development Server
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
echo [1/4] Activating virtual environment...
call env\Scripts\activate.bat
if errorlevel 1 (
    echo [ERROR] Failed to activate virtual environment!
    pause
    exit /b 1
)
echo [OK] Virtual environment activated
echo.

REM Check if .env file exists
if not exist ".env" (
    echo [WARNING] .env file not found!
    echo Creating default .env file...
    (
        echo SECRET_KEY='django-insecure-#*thtdw6@3^&$jv45q_p^^^91=8yzsn#xv=2-@alo-880i*00n*c'
        echo DEBUG=True
        echo ADMIN_EMAIL=""
    ) > .env
    echo [OK] .env file created
    echo.
)

REM Create media directories if they don't exist
echo [2/4] Setting up media directories...
if not exist "media\" mkdir media
if not exist "media\course_materials\" mkdir media\course_materials
if not exist "media\course_thumbnails\" mkdir media\course_thumbnails
if not exist "media\lesson_attachments\" mkdir media\lesson_attachments
if not exist "media\avatars\" mkdir media\avatars
if not exist "media\support_tickets\" mkdir media\support_tickets
echo [OK] Media directories ready
echo.

REM Run migrations
echo [3/4] Running database migrations...
python manage.py migrate
if errorlevel 1 (
    echo [ERROR] Migration failed!
    echo.
    pause
    exit /b 1
)
echo [OK] Migrations completed
echo.

REM Collect static files (optional, comment out if not needed)
REM echo [4/4] Collecting static files...
REM python manage.py collectstatic --noinput
REM echo [OK] Static files collected
REM echo.

REM Start the development server
echo [4/4] Starting development server...
echo.
echo ========================================
echo    Server Status: RUNNING
echo ========================================
echo.
echo    Local:     http://127.0.0.1:8000/
echo    Admin:     http://127.0.0.1:8000/admin/
echo.
echo Press Ctrl+C to stop the server
echo ========================================
echo.

python manage.py runserver

REM If server stops, wait for user input
echo.
echo ========================================
echo Server stopped.
echo ========================================
pause