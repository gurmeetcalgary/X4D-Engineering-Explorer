@echo off
title X4D Engineering Explorer Developer Tools
color 0A

cd /d "%~dp0"

:MENU
cls

echo ================================================================
echo                 X4D Engineering Explorer
echo                      Developer Tools
echo ================================================================
echo.
echo ---------------------- Application -----------------------------
echo.
echo  1. Initialize Project
echo  2. Run Application
echo  3. Build Debug EXE
echo  4. Create Release ZIP
echo  5. Create Portable Windows App
echo  6. Clean Build
echo  7. Update Python Packages
echo.
echo -------------------------- Git ---------------------------------
echo.
echo  8. Git Status
echo  9. Git Commit
echo 10. Git Push
echo 11. Git Pull
echo.
echo ------------------------ Utilities -----------------------------
echo.
echo 12. Open VS Code
echo 13. Open GitHub Repository
echo 14. Open Project Folder
echo 15. Open Release Folder
echo 16. Open Log Folder
echo.
echo -------------------------- Exit --------------------------------
echo.
echo  0. Exit
echo.
set /p choice=Select option:

if "%choice%"=="1" goto INIT
if "%choice%"=="2" goto RUN
if "%choice%"=="3" goto BUILD
if "%choice%"=="4" goto RELEASE
if "%choice%"=="5" goto PORTABLE
if "%choice%"=="6" goto CLEAN
if "%choice%"=="7" goto UPDATE

if "%choice%"=="8" goto GITSTATUS
if "%choice%"=="9" goto GITCOMMIT
if "%choice%"=="10" goto GITPUSH
if "%choice%"=="11" goto GITPULL

if "%choice%"=="12" goto VSCODE
if "%choice%"=="13" goto GITHUB
if "%choice%"=="14" goto PROJECT
if "%choice%"=="15" goto RELEASEFOLDER
if "%choice%"=="16" goto LOGFOLDER

if "%choice%"=="0" goto END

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

:PORTABLE
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Build.ps1" -Release

if exist "%~dp0release" (
    explorer "%~dp0release"
)

echo.
echo Portable Windows application created.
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

:GITPULL
git pull
pause
goto MENU

:VSCODE
code .
goto MENU

:GITHUB
start https://github.com/gurmeetcalgary/X4D-Engineering-Explorer
goto MENU

:PROJECT
explorer "%~dp0"
goto MENU

:RELEASEFOLDER
if not exist "%~dp0release" mkdir "%~dp0release"
explorer "%~dp0release"
goto MENU

:LOGFOLDER
if not exist "%TEMP%\X4D_Engineering_Explorer\Logs" mkdir "%TEMP%\X4D_Engineering_Explorer\Logs"
explorer "%TEMP%\X4D_Engineering_Explorer\Logs"
goto MENU

:END
exit
