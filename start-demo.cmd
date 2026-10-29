@echo off
cd /d "%~dp0demo"
start "Mesh Scout demo browser" http://127.0.0.1:8765/gpu-cube.html
py demo-server.py
pause
