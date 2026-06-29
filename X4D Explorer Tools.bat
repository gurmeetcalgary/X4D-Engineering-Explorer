@echo off
title X4D Explorer Tools
cd /d "%~dp0"

:MENU
cls
echo =============================================
echo        X4D Engineering Explorer Tools
echo =============================================
echo.
echo 1. Initialize Project
echo 2. Run Application
echo 3. Build EXE
echo 4. Create Release ZIP
echo 5. Clean Project
echo 6. Update Python Packages
echo 7. Open VS Code
echo 8. Git Status
echo 9. Git Commit
echo 10. Git Push
echo 11. Exit
echo.
set /p choice=Select option: 

if "%choice%"=="1" goto INIT
if "%choice%"=="2" goto RUN
if "%choice%"=="3" goto BUILD
if "%choice%"=="4" goto RELEASE
if "%choice%"=="5" goto CLEAN
if "%choice%"=="6" goto UPDATE
if "%choice%"=="7" goto VSCODE
if "%choice%"=="8" goto GITSTATUS
if "%choice%"=="9" goto GITCOMMIT
if "%choice%"=="10" goto GITPUSH
if "%choice%"=="11" goto END

goto MENU

:INIT
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Build.ps1" -Init
pause
goto MENU

:RUN
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Build.ps1" -Run
pause
goto MENU

:BUILD
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Build.ps1" -Build
pause
goto MENU

:RELEASE
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Build.ps1" -Release
pause
goto MENU

:CLEAN
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Build.ps1" -Clean
pause
goto MENU

:UPDATE
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Build.ps1" -UpdatePackages
pause
goto MENU

:VSCODE
code .
pause
goto MENU

:GITSTATUS
git status
pause
goto MENU

:GITCOMMIT
set /p msg=Enter commit message: 
git add .
git commit -m "%msg%"
pause
goto MENU

:GITPUSH
git push
pause
goto MENU

:END
exit
