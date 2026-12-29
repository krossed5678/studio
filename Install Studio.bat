@echo off
setlocal
title Install the Studio
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
echo.
echo  This sets up your Studio in C:\Studio. It gets these things from their makers, all free:
echo.
echo    Python 3.12          python.org            25 MB
echo    Blender 5.2          blender.org          400 MB
echo    Voice programs       pypi.org, pytorch.org  3 GB
echo    Voices and hearing   huggingface.co         9 GB
echo    A drawing browser    playwright.dev       200 MB
echo.
echo  Each of them has its own licence. By going on you accept those.
echo  It takes about an hour, depending on your internet. Nothing else on this computer is changed.
echo.
if /i "%~1"=="/go" goto go
echo  Press Enter to start, or close this window.
pause >nul
:go
if exist "%PY%" goto run
echo  Getting Python ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$f=Join-Path $env:TEMP 'python-3.12.10-amd64.exe'; [Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' -OutFile $f -UseBasicParsing; $s=Get-AuthenticodeSignature $f; if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'Python Software Foundation'){Remove-Item $f; Write-Host ' This file is not from Python. Stopped.'; exit 1}; $p=Start-Process $f -ArgumentList '/quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_doc=0' -Wait -PassThru; exit $p.ExitCode"
if not exist "%PY%" (echo  Python could not be installed. Get version 3.12 from python.org, then start this again. & pause & exit /b 1)
:run
"%PY%" install.py %2 %3 %4 %5 %6 %7 %8 %9
echo.
pause
