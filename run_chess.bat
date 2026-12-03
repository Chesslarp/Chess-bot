@echo off
cd /d "C:\Users\dwell\Desktop\Chess bot"
python -m watchdog.watchmedo auto-restart -p "*.py" -R python chess_ai.py
pause