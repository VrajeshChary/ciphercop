@echo off
title GarudaSense Tactical Command Gateway — CipherCop 2026
echo ===============================================================================
echo     GARUDASENSE: Edge Aerial AI, Crowd Physics ^& BSA-2023 Forensics
echo     Track 1: AI for Smart Public Safety - Team Hacksmiths United
echo ===============================================================================
echo.
echo  Launching GarudaSense Command Gateway:
echo   - Tactical Dashboard:  http://127.0.0.1:8000
echo   - Interactive API Docs: http://127.0.0.1:8000/docs
echo ===============================================================================
echo.
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
