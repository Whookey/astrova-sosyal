@echo off
rem Tek seferlik kurulum: sanal ortam, paketler ve gunluk gorev.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
  echo Sanal ortam olusturuluyor...
  python -m venv venv || goto :hata
)

echo Paketler kuruluyor...
"venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
"venv\Scripts\python.exe" -m pip install --quiet "edge-tts>=7" "Pillow>=10" || goto :hata

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo.
  echo UYARI: ffmpeg bulunamadi. Video kurgulanamaz.
  echo   winget install Gyan.FFmpeg
  echo.
)

if not exist ".env" (
  copy ".env.ornek" ".env" >nul
  echo .env olusturuldu - Supabase ve Instagram bilgilerini gir.
)

echo Gunluk gorev kaydediliyor (her gun 10:00)...
schtasks /Create /F /SC DAILY /ST 10:00 /TN "Astrova Instagram" ^
  /TR "\"%~dp0calistir.bat\"" >nul 2>nul
if errorlevel 1 (
  echo Gorev kaydedilemedi - bu pencereyi yonetici olarak calistir.
) else (
  echo Gorev kaydedildi. Her gun 10:00'da kendiliginden calisir.
)

echo.
echo Kurulum bitti. Denemek icin:  calistir.bat --yayinlama
goto :son

:hata
echo.
echo Kurulum basarisiz oldu.

:son
pause
