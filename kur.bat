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
rem
rem 15:30, 21:00 ve 23:45 gorevleri artik --telafi kullaniyor: kendi slotuna
rem gecmeden once o saate kadar olan slotlardan hala paylasilmamis olanlari
rem da tamamliyor. Sebebi yasanmis bir bosluk: bilgisayar 10:00'da kapaliysa
rem sabah slotu hic uretilmiyordu ve gunu hic goren baska bir surec yoktu.
rem 23:45'teki dorduncu gorev, akim saatindeki gorev de kacirilmissa son bir
rem deneme - "gunde uc video kesinlikle atilsin" kurali boylece koda yaziliyor.
echo Gunluk gorevler kaydediliyor (10:00, 15:30, 21:00, 23:45 telafi)...
schtasks /Create /F /SC DAILY /ST 10:00 /TN "Astrova Instagram" ^
  /TR "\"%~dp0calistir.bat\"" >nul 2>nul
set ilk=%errorlevel%

schtasks /Create /F /SC DAILY /ST 15:30 /TN "Astrova Instagram Ogle" ^
  /TR "\"%~dp0calistir.bat\" --telafi 2" >nul 2>nul
set ikinci=%errorlevel%

schtasks /Create /F /SC DAILY /ST 21:00 /TN "Astrova Instagram Aksam" ^
  /TR "\"%~dp0calistir.bat\" --telafi 3" >nul 2>nul
set ucuncu=%errorlevel%

schtasks /Create /F /SC DAILY /ST 23:45 /TN "Astrova Instagram Telafi" ^
  /TR "\"%~dp0calistir.bat\" --telafi 3" >nul 2>nul
set dorduncu=%errorlevel%

rem Bilgisayar o saatte uykuda ya da kapaliysa gorev sessizce kayboluyordu -
rem ne uyanip calisiyordu ne de geri donulunce telafi ediliyordu. Ikisi de
rem gorev Zamanlayici'nin kendi "Ayarlar" sekmesinde ve schtasks'in komut
rem satirindan ayarlanamiyor; PowerShell'in ScheduledTasks modulu gerekiyor.
echo Gorevlerin uyku/kapaliyken kacirilmamasi icin ayarlari guncelleniyor...
powershell -NoProfile -Command ^
  "$ayar = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -MultipleInstances IgnoreNew -DontStopOnIdleEnd; foreach ($ad in 'Astrova Instagram','Astrova Instagram Ogle','Astrova Instagram Aksam','Astrova Instagram Telafi') { try { Set-ScheduledTask -TaskName $ad -Settings $ayar -ErrorAction Stop | Out-Null } catch { Write-Host \"  uyari: $ad ayarlanamadi - $_\" } }"

if %ilk%==0 if %ikinci%==0 if %ucuncu%==0 if %dorduncu%==0 (
  echo Gorevler kaydedildi. Her gun 10:00, 15:30, 21:00 ve 23:45'te kendiliginden
  echo calisir; bilgisayar o saatlerde uykudaysa uyandirip calistirir, kapaliysa
  echo acilir acilmaz kacirilani yakalar.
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
