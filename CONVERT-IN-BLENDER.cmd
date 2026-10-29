@echo off
setlocal
chcp 65001 >nul
if "%~1"=="" (
  echo Mesh Scout v0.4 - Blender Converter
  echo.
  echo Перетащи GLB, FBX, OBJ, STL или Mesh Scout ZIP на этот файл.
  echo Опционально: CONVERT-IN-BLENDER.cmd model.glb BLEND,FBX,OBJ,GLB
  echo.
  pause
  exit /b 1
)
set "MESH_INPUT=%~f1"
set "MESH_FORMATS=%~2"
if "%MESH_FORMATS%"=="" set "MESH_FORMATS=BLEND,FBX"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0blender\tools\convert-file.ps1" -InputFile "%MESH_INPUT%" -Formats "%MESH_FORMATS%"
set "RESULT=%ERRORLEVEL%"
echo.
if %RESULT% NEQ 0 echo Конвертация не завершена. Проверь сообщения выше.
if %RESULT% EQU 0 echo Конвертация завершена.
pause
exit /b %RESULT%
