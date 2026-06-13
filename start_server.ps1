# PowerShell script to start the Django development server
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Starting YML-Hub Development Server" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Activate virtual environment
& .\env\Scripts\Activate.ps1

# Run migrations (if needed)
Write-Host "Running database migrations..." -ForegroundColor Yellow
python manage.py migrate

Write-Host ""
Write-Host "Starting development server..." -ForegroundColor Green
Write-Host ""
Write-Host "Server will be available at: http://127.0.0.1:8000/" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Yellow
Write-Host ""

# Start the server
python manage.py runserver

