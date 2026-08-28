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

rem Gunde iki paylasim. Ucuncu bir gonderi ayni kitleye ayni gun ucuncu kez
rem gorunmek demek ve erisimi boluyor; ikisi, yeni bir hesabin duzenli
rem gorunmesi icin yeterli. Saatler Turkiye'de akisin en kalabalik oldugu iki
rem aralik disinda kalmayacak sekilde: sabah ve aksam.
echo Gunluk gorevler kaydediliyor (10:00 ve 20:30)...
schtasks /Create /F /SC DAILY /ST 10:00 /TN "Astrova Instagram" ^
  /TR "\"%~dp0calistir.bat\"" >nul 2>nul
set ilk=%errorlevel%

rem Ikinci gonderi sirada iki kaydirilmis formati kullaniyor: ayni gun ayni
rem formati iki kez paylasmak hem sikici hem tekrar sinyali.
schtasks /Create /F /SC DAILY /ST 20:30 /TN "Astrova Instagram Aksam" ^
  /TR "\"%~dp0calistir.bat\" --kaydir 2" >nul 2>nul
set ikinci=%errorlevel%

if %ilk%==0 if %ikinci%==0 (
  echo Gorevler kaydedildi. Her gun 10:00 ve 20:30'da kendiliginden calisir.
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
