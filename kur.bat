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

rem Gunde uc paylasim. Bir paylasim gunde bir kez gorunmek demek ve yeni bir
rem hesabin akista yer tutmasi icin yetmiyor; ucu, ayni kisiye ucuncu kez
rem gorunmek degil, gunun uc ayri kalabalik saatinde ayri kisilere gorunmek
rem oluyor. Saatler Turkiye'de akisin doldugu uc aralik: sabah, ogleden sonra
rem ve aksam.
rem
rem --kaydir gunun kacinci slotu oldugunu soyluyor (0, 1, 3). Hangi formatin
rem uretilecegine gunun plani karar veriyor (sosyal/plan.py): uc slot uc ayri
rem amac obeginden geliyor ve ayni gun ayni format iki kez paylasilmiyor.
echo Gunluk gorevler kaydediliyor (10:00, 15:30, 21:00)...
schtasks /Create /F /SC DAILY /ST 10:00 /TN "Astrova Instagram" ^
  /TR "\"%~dp0calistir.bat\"" >nul 2>nul
set ilk=%errorlevel%

schtasks /Create /F /SC DAILY /ST 15:30 /TN "Astrova Instagram Ogle" ^
  /TR "\"%~dp0calistir.bat\" --kaydir 1" >nul 2>nul
set ikinci=%errorlevel%

schtasks /Create /F /SC DAILY /ST 21:00 /TN "Astrova Instagram Aksam" ^
  /TR "\"%~dp0calistir.bat\" --kaydir 3" >nul 2>nul
set ucuncu=%errorlevel%

if %ilk%==0 if %ikinci%==0 if %ucuncu%==0 (
  echo Gorevler kaydedildi. Her gun 10:00, 15:30 ve 21:00'de kendiliginden calisir.
) else (
  echo Gorev kaydedilemedi - bu pencereyi yonetici olarak calistir.
)

echo.
echo Kurulum bitti. Denemek icin:  calistir.bat --yayinlama
goto :son

:hata
echo.
echo Kurulum basarisiz oldu.

:son
pause
