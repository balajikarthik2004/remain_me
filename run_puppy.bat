@echo off
echo.
echo  ======================================================
echo    🐶 Cute Desktop Puppy — Desktop Companion Suite
echo  ======================================================
echo.
echo  Controls:
echo    Ctrl+B       = Toggle Awake Mode
echo    Ctrl+Shift+Q = Summon / Hide Puppy
echo    Left-Click   = Pet Puppy (Watch him wag and bark happily!)
echo    Double-Click = Call Puppy to cursor
echo    Drag         = Move Puppy anywhere
echo    Right-Click  = Settings, reminders, focus session, and more
echo.
echo  *happy puppy wags* ♡
echo.

cd /d "%~dp0"
start "" pythonw "desktop_companion.pyw" --char Puppy
if %ERRORLEVEL% NEQ 0 (
    start "" python "desktop_companion.pyw" --char Puppy
)
timeout /t 2 >nul
