@echo off
REM Drag-and-drop helper: drop .amr files or folders onto this .bat
python "%~dp0amr_to_mp3.py" %*
pause
