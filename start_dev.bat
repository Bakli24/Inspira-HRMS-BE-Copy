@echo off
echo Starting HRMS Development Server...
echo.
echo Access URLs:
echo   API: http://localhost:8000
echo   Docs: http://localhost:8000/docs  
echo   Admin: http://localhost:8000/admin
echo.
uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
pause