@echo off
rem Loads the Visual Studio x64 environment, then runs tools\build_release.py.
setlocal
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
for /f "usebackq delims=" %%i in (`"%VSWHERE%" -latest -products * -property installationPath`) do set "VSDIR=%%i"
if not defined VSDIR (
  echo Visual Studio was not found.
  exit /b 2
)
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 2
set "PATH=%VSDIR%\VC\Tools\Llvm\x64\bin;%PATH%"
python "%~dp0build_release.py" %*
exit /b %ERRORLEVEL%
