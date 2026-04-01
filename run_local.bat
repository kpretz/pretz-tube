@echo off
echo Starting Pretz-Tube local development server...
echo.

REM Check if .env file exists
if not exist .env (
    echo WARNING: .env file not found!
    echo Please copy .env.example to .env and configure your settings.
    echo.
    echo You'll need a YouTube API key to use search functionality.
    echo Get one from: https://console.cloud.google.com/
    echo.
    pause
    exit /b 1
)

REM Load environment variables from .env file
for /f "usebackq tokens=1,2 delims==" %%G in (".env") do (
    if not "%%G"=="" if not "%%H"=="" (
        set %%G=%%H
    )
)

echo Environment loaded from .env file
echo Starting Flask development server...
echo.
echo Access your app at: http://localhost:5000
echo Press Ctrl+C to stop the server
echo.

REM Set Flask environment
set FLASK_ENV=development
set FLASK_DEBUG=1

REM Run the Flask app
python app.py