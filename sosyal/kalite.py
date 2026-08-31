"""Render sonrası kalite denetimi.

Otomatik bir sistemin en tehlikeli hâli, bozuk bir çıktıyı sessizce
paylaşmasıdır: sesi olmayan bir video, yarısı siyah bir kare, yanlış
çözünürlük. Hiçbiri üretim sırasında hata vermiyor — ffmpeg dosyayı yazıyor,
Instagram kabul ediyor, video yayına giriyor ve sorun ancak biri izlediğinde
görülüyor.

Bu yüzden yayından önce dosyaya bakılıyor:

  · dosya var mı ve makul büyüklükte mi
  · çözünürlük 1080x1920, kare hızı 30, kodek H.264 mü
  · ses var mı, doğru kodekte mi, süresi videoyla uyuşuyor mu
  · ses tepe seviyesi kırpılıyor mu (0 dB'ye dayanmış mı)
  · sesin tamamı sessizlik mi
  · videonun içinde tamamen siyah bölüm var mı
  · örneklenen kareler gerçekten dolu mu (boş kare üretilmiş olabilir)

Denetim sorun listesi döndürüyor. Liste boşsa video yayına uygun; değilse
sebep yazılı ve yayın yapılmıyor — bozuk bir videoyu paylaşmak, o gün hiç
paylaşmamaktan kötü.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

BEKLENEN_GENISLIK = 1080
BEKLENEN_YUKSEKLIK = 1920
BEKLENEN_KARE_HIZI = 30

# Reels için makul süre aralığı. Altında video anlatamıyor, üstünde
# tamamlanma oranı düşüyor.
EN_KISA_SN = 12.0
EN_UZUN_SN = 48.0

# Ses tepe seviyesi bunun üstündeyse kırpılma riski var (dBFS).
TEPE_SINIRI = -0.5
# Ortalama seviye bunun altındaysa video pratikte sessiz.
SESSIZLIK_SINIRI = -50.0


def _ffprobe(video: Path) -> dict:
    sonuc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_name,codec_type,width,height,r_frame_rate,duration",
            "-show_entries", "format=duration,size,bit_rate",
            "-of", "json", str(video),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(sonuc.stdout)


def _ses_olcumu(video: Path) -> tuple[float, float]:
    """Ses tepe ve ortalama seviyesi (dBFS). Ölçülemezse (0, 0)."""
    sonuc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(video), "-af", "volumedetect",
         "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    tepe = ortalama = 0.0
    for satir in sonuc.stderr.splitlines():
        if "max_volume:" in satir:
            tepe = float(satir.split("max_volume:")[1].strip().split()[0])
        elif "mean_volume:" in satir:
            ortalama = float(satir.split("mean_volume:")[1].strip().split()[0])
    return tepe, ortalama


def _siyah_bolumler(video: Path) -> list[str]:
    """Tamamen siyah bölümlerin başlangıç saniyeleri."""
    sonuc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(video),
         "-vf", "blackdetect=d=0.4:pix_th=0.06", "-an", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    bulunanlar = []
    for satir in sonuc.stderr.splitlines():
        if "black_start" in satir:
            bulunanlar.append(satir.strip())
    return bulunanlar


def _kare_doluluk(video: Path, saniye: float) -> float:
    """Bir karenin ortalama parlaklığı (0-1). Boş kare üretimini yakalıyor."""
    sonuc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(saniye),
         "-i", str(video), "-frames:v", "1", "-vf", "scale=64:114,format=gray",
         "-f", "rawvideo", "-"],
        capture_output=True,
    )
    ham = sonuc.stdout
    if not ham:
        return -1.0
    return sum(ham) / len(ham) / 255


def denetle(video: Path, beklenen_sure: float | None = None) -> list[str]:
    """Videoyu denetler; sorun listesi döner (boşsa video temiz)."""
    sorunlar: list[str] = []

    if not video.exists():
        return ["Video dosyası yok"]
    boyut = video.stat().st_size
    if boyut < 200_000:
        return [f"Video dosyası çok küçük: {boyut} bayt"]

    try:
        bilgi = _ffprobe(video)
    except (subprocess.CalledProcessError, json.JSONDecodeError) as hata:
        return [f"Video okunamadı: {hata}"]

    video_akis = next(
        (a for a in bilgi.get("streams", []) if a.get("codec_type") == "video"), None
    )
    ses_akis = next(
        (a for a in bilgi.get("streams", []) if a.get("codec_type") == "audio"), None
    )

    if video_akis is None:
        sorunlar.append("Görüntü akışı yok")
    else:
        if (video_akis.get("width"), video_akis.get("height")) != (
            BEKLENEN_GENISLIK,
            BEKLENEN_YUKSEKLIK,
        ):
            sorunlar.append(
                f"Çözünürlük {video_akis.get('width')}x{video_akis.get('height')}, "
                f"beklenen {BEKLENEN_GENISLIK}x{BEKLENEN_YUKSEKLIK}"
            )
        if video_akis.get("codec_name") != "h264":
            sorunlar.append(f"Görüntü kodeki {video_akis.get('codec_name')}, beklenen h264")
        oran = video_akis.get("r_frame_rate", "0/1")
        try:
            pay, payda = (int(p) for p in oran.split("/"))
            fps = pay / payda if payda else 0
        except ValueError:
            fps = 0
        if abs(fps - BEKLENEN_KARE_HIZI) > 0.5:
            sorunlar.append(f"Kare hızı {fps:.2f}, beklenen {BEKLENEN_KARE_HIZI}")

    if ses_akis is None:
        sorunlar.append("Ses akışı yok")
    elif ses_akis.get("codec_name") != "aac":
        sorunlar.append(f"Ses kodeki {ses_akis.get('codec_name')}, beklenen aac")

    sure = float(bilgi.get("format", {}).get("duration") or 0)
    if sure < EN_KISA_SN:
        sorunlar.append(f"Video çok kısa: {sure:.1f} sn")
    elif sure > EN_UZUN_SN:
        sorunlar.append(f"Video çok uzun: {sure:.1f} sn")
    if beklenen_sure and abs(sure - beklenen_sure) > 1.5:
        sorunlar.append(
            f"Süre beklenenden sapıyor: {sure:.1f} sn (beklenen {beklenen_sure:.1f})"
        )

    if ses_akis is not None:
        tepe, ortalama = _ses_olcumu(video)
        if tepe > TEPE_SINIRI:
            sorunlar.append(f"Ses kırpılıyor olabilir: tepe {tepe:.1f} dB")
        if ortalama < SESSIZLIK_SINIRI:
            sorunlar.append(f"Ses neredeyse sessiz: ortalama {ortalama:.1f} dB")

    siyahlar = _siyah_bolumler(video)
    if siyahlar:
        sorunlar.append(f"Siyah bölüm bulundu: {siyahlar[0]}")

    # Örnekleme: başta, ortada ve sonda kareler gerçekten dolu mu.
    for oran in (0.08, 0.5, 0.92):
        doluluk = _kare_doluluk(video, sure * oran)
        if doluluk < 0:
            sorunlar.append(f"{oran:.0%} anında kare okunamadı")
        elif doluluk < 0.012:
            sorunlar.append(f"{oran:.0%} anındaki kare neredeyse boş")

    return sorunlar
