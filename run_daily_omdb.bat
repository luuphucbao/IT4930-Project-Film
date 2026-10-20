@echo off
:: IT4930 - Automated Daily OMDb Ingestion
cd /d "%~dp0"
echo ======================================================================
echo DANG KICH HOAT TIEN TRINH DAILY OMDB INGESTION...
echo ======================================================================
if "%~1"=="" (
    python "src\01_data_pipeline\daily_omdb.py" --limit 1000
) else (
    python "src\01_data_pipeline\daily_omdb.py" %*
)
if %ERRORLEVEL% EQU 0 (
    echo [OK] Hoan tat phien Ingestion hom nay thanh cong!
) else (
    echo [LOI] Co loi xay ra trong qua trinh goi API!
)
