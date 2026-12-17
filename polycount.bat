@echo off
rem Drag .glb / .gltf / .obj files (or folders) onto this file to count their polygons.
python "%~dp0polycount.py" %*
echo.
pause
