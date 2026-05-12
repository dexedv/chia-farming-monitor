@echo off
set EXPORTERS_DIR=%~dp0..\exporters
cd /d "%EXPORTERS_DIR%"
echo Starting Chia Node Exporter (port 9662)...
start "" /B py chia-exporter.py
echo Starting Chia Price Exporter (port 9663)...
start "" /B py chia-price-exporter.py
echo.
echo  Node Metrics:   http://localhost:9662/metrics
echo  Price Metrics:  http://localhost:9663/metrics
echo  Dashboard:      http://localhost:3000/d/chia-monitor
pause
