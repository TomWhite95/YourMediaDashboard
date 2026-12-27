@echo off
setlocal
cd /d "%~dp0"
set "PLAY=%~dp0..\play"
set "HELP=Try again, or copy the files from the backup folder yourself."
if not exist "backup\PGR2.exe" goto nothing
for /f %%p in ('tasklist /nh /fi "imagename eq PGR2.exe"') do if /i "%%p"=="PGR2.exe" goto running
call :hash "PGR2-guide.exe"
set "MINE=%H%"
call :hash "%PLAY%\PGR2.exe"
if /i not "%H%"=="%MINE%" goto notnow
ver >nul
if exist "%PLAY%\achievements.toml" copy /b /y "%PLAY%\achievements.toml" "backup\achievements-guide.toml" >nul
if errorlevel 1 goto failed
copy /b /y "backup\PGR2.exe" "%PLAY%\PGR2.exe" >nul
if errorlevel 1 goto failed
if exist "backup\achievements-original.toml" copy /b /y "backup\achievements-original.toml" "%PLAY%\achievements.toml" >nul
if errorlevel 1 goto failed
echo Undone: the original game and its own achievements are back.
echo Your guide's unlocks are kept in the backup folder, and come back if you install again.
goto end
:nothing
echo There is nothing to undo.
goto end
:notnow
echo The guide's achievements are not installed now. Nothing was changed.
goto end
:running
echo Project Gotham Racing 2 is running. Close it, then run this again.
goto end
:failed
echo A file could not be copied. %HELP%
goto end
:hash
set "H="
for /f "skip=1 delims=" %%h in ('certutil -hashfile %1 SHA256') do if not defined H set "H=%%h"
exit /b
:end
echo.
pause
