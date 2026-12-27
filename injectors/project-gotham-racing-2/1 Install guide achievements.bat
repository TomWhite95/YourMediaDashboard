@echo off
setlocal
cd /d "%~dp0"
set "PLAY=%~dp0..\play"
set "ORIG=bf7a9e7008a0bf448704c3af06d23d6d384f441aae79cd88db06cd631ffd0f3d"
set "MINE=16a9ca64b83721ca1c2ebbc8bb983aa5c198abfb73f1c82e9b8205c58b1d7b9c"
set "HELP=If the game no longer starts, run 2 Undo."
if not exist "%PLAY%\PGR2.exe" goto nogame
for /f %%p in ('tasklist /nh /fi "imagename eq PGR2.exe"') do if /i "%%p"=="PGR2.exe" goto running
call :hash "%PLAY%\PGR2.exe"
if /i "%H%"=="%MINE%" goto already
if /i not "%H%"=="%ORIG%" goto version
call :hash "PGR2-guide.exe"
if /i not "%H%"=="%MINE%" goto damaged
if not exist backup mkdir backup
copy /b /y "%PLAY%\PGR2.exe" "backup\PGR2.exe" >nul
if errorlevel 1 goto failed
if exist "%PLAY%\achievements.toml" copy /b /y "%PLAY%\achievements.toml" "backup\achievements-original.toml" >nul
if errorlevel 1 goto failed
copy /b /y "PGR2-guide.exe" "%PLAY%\PGR2.exe" >nul
if errorlevel 1 goto failed
if exist "backup\achievements-guide.toml" copy /b /y "backup\achievements-guide.toml" "%PLAY%\achievements.toml" >nul
echo Installed: 183 achievements, 1000 G.
echo The first start takes about 30 seconds longer than usual, once.
goto end
:nogame
echo PGR2.exe was not found in the play folder. Nothing was changed.
goto end
:already
echo Your guide's achievements are already installed.
goto end
:version
echo This was made for version 1.6.4 of the game, and yours is a different one.
echo Nothing was changed.
goto end
:damaged
echo PGR2-guide.exe is missing or damaged. Nothing was changed.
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
