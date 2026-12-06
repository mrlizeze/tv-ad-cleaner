@echo off
chcp 65001 >nul
cd /d %~dp0
python -m tv_ad_cleaner wizard
pause
