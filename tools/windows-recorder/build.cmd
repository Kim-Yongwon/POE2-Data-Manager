@echo off
setlocal
cd /d "%~dp0"
set "fx=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319"
set "wm=%SystemRoot%\System32\WinMetadata"
"%fx%\csc.exe" /nologo /platform:x64 /target:winexe /optimize+ /codepage:65001 /out:POE2-Recorder.exe /r:"%fx%\System.Threading.Tasks.dll" /r:"%fx%\System.Runtime.dll" /r:"%fx%\System.Runtime.WindowsRuntime.dll" /r:"%fx%\System.Runtime.InteropServices.WindowsRuntime.dll" /r:"%wm%\Windows.Foundation.winmd" /r:"%wm%\Windows.Graphics.winmd" /r:"%wm%\Windows.Media.winmd" /r:"%wm%\Windows.Storage.winmd" /r:"%wm%\Windows.System.winmd" /r:"%wm%\Windows.UI.winmd" Recorder.cs
if errorlevel 1 exit /b 1
if /i "%~1"=="build" exit /b 0
start "" "%~dp0POE2-Recorder.exe"