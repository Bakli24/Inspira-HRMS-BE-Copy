@echo off
echo ================================================
echo Employee Password Update Script
echo ================================================
echo.
echo This script will update all employee passwords to:
echo Format: OneI@[last4digits of Employee ID]
echo Example: IEIPL2708 -> OneI@2708
echo.
echo Options:
echo 1. Dry Run (Preview only)
echo 2. Update All Passwords
echo 3. Update Single Employee
echo 4. Exit
echo.

set /p choice="Enter your choice (1-4): "

if "%choice%"=="1" (
    echo.
    echo Running dry run preview...
    .venv\Scripts\python.exe scripts\update_user_passwords.py
) else if "%choice%"=="2" (
    echo.
    echo WARNING: This will update ALL employee passwords!
    set /p confirm="Are you sure? (y/n): "
    if /i "%confirm%"=="y" (
        .venv\Scripts\python.exe scripts\update_user_passwords.py --execute --confirm
    ) else (
        echo Operation cancelled.
    )
) else if "%choice%"=="3" (
    echo.
    set /p empid="Enter Employee ID: "
    echo.
    echo Preview for employee %empid%:
    .venv\Scripts\python.exe scripts\update_user_passwords.py --employee-id %empid%
    echo.
    set /p confirm="Update this employee's password? (y/n): "
    if /i "%confirm%"=="y" (
        .venv\Scripts\python.exe scripts\update_user_passwords.py --employee-id %empid% --execute --confirm
    ) else (
        echo Operation cancelled.
    )
) else if "%choice%"=="4" (
    echo Goodbye!
) else (
    echo Invalid choice!
)

echo.
pause
