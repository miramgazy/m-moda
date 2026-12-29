@echo off
setlocal
echo ========================================================
echo   Building MMODA Print Agent (Portable Single-File EXE)
echo ========================================================
echo.

where dotnet >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] .NET 8 SDK is not installed!
    echo Download from: https://dotnet.microsoft.com/en-us/download/dotnet/8.0
    pause
    exit /b 1
)

dotnet publish MmodaPrintAgent.csproj ^
    -c Release ^
    -r win-x64 ^
    --self-contained true ^
    -p:PublishSingleFile=true ^
    -p:IncludeNativeLibrariesForSelfExtract=true ^
    -o dist

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Build failed!
    pause
    exit /b 1
)

echo.
echo [OK] Build complete!
echo Executable: %~dp0dist\MmodaPrintAgent.exe
echo.
pause
