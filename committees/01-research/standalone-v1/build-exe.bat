@echo off
rem Builds ONE file: dist\CCJE-Research-Platform.exe  (needs Python + internet, only on THIS computer, once)
cd /d "%~dp0"
echo.
echo  Building CCJE-Research-Platform.exe. The first time takes about 3-5 minutes. Please wait...
echo.
set PYCMD=py -3
where py >nul 2>nul || set PYCMD=python
%PYCMD% -m venv .build-venv || goto fail
".build-venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt pyinstaller || goto fail
".build-venv\Scripts\python.exe" build_exe.py || goto fail
copy /y INSTALL-DEAN.txt dist\INSTALL-DEAN.txt >nul
> "dist\Start-for-other-computers.bat" echo @echo off
>> "dist\Start-for-other-computers.bat" echo cd /d "%%~dp0"
>> "dist\Start-for-other-computers.bat" echo CCJE-Research-Platform.exe --network
>> "dist\Start-for-other-computers.bat" echo pause
> "dist\Install-AI.bat" echo @echo off
>> "dist\Install-AI.bat" echo cd /d "%%~dp0"
>> "dist\Install-AI.bat" echo CCJE-Research-Platform.exe ai-setup
echo.
echo  ===== DONE =====
echo  The ONE file to give the Dean is:  dist\CCJE-Research-Platform.exe
echo  (The other files in dist are optional extras.)
echo.
start "" "%~dp0dist"
pause
exit /b 0
:fail
echo.
echo  Something went wrong. Make sure Python is installed (with "Add python.exe to PATH") and the internet works.
echo  Then double-click this file again. If it still fails, take a photo of this window.
pause
exit /b 1
