"""Kareler + ses → Instagram Reels videosu.

ffmpeg doğrudan çağrılıyor, bir sarmalayıcı üzerinden değil: burada yapılan iş
tek bir concat ve tek bir encode, ve arada bir şey ters gittiğinde okunacak şey
ffmpeg'in kendi hata satırı.

Instagram'ın Reels için kabul ettiği biçim dar: H.264 yüksek profil, AAC ses,
MP4 kabı, dikey 9:16. Bunların dışındaki bir dosya yükleme sırasında değil,
işlemenin ortasında "ERROR" durumuna düşüyor ve sebebi söylenmiyor — o yüzden
parametreler burada sabit.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .ayar import CIZIM_GENISLIK, CIZIM_YUKSEKLIK, GENISLIK, KARE_HIZI, YUKSEKLIK
from .gorsel import GEZINME_X, GEZINME_Y


class KurguHatasi(RuntimeError):
    pass


def _calistir(komut: list[str]) -> None:
    sonuc = subprocess.run(komut, capture_output=True, text=True)
    if sonuc.returncode != 0:
        # ffmpeg'in son satırları hatayı söyler; tamamı çok uzun.
        kuyruk = "\n".join(sonuc.stderr.strip().splitlines()[-12:])
        raise KurguHatasi(f"ffmpeg başarısız:\n{kuyruk}")


def videoyu_kur(
    kareler: list[Path],
    sesler: list[tuple[Path, float]],
    klasor: Path,
    hedef: Path,
) -> Path:
    """Her kareyi kendi sahnesinin süresi kadar gösterir, sesleri arka arkaya ekler."""
    if len(kareler) != len(sesler):
        raise KurguHatasi("Kare ve ses sayısı eşleşmiyor.")

    klasor.mkdir(parents=True, exist_ok=True)

    # Sahne aralarına 250 ms nefes payı: sesler dip dibe eklendiğinde anlatım
    # robot gibi çıkıyor ve sahne geçişi de duyulmuyor.
    bosluk = 0.25

    ses_listesi = klasor / "sesler.txt"
    sessizlik = klasor / "sessizlik.mp3"
    _calistir(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"anullsrc=r=44100:cl=mono",
            "-t", str(bosluk), "-q:a", "9", str(sessizlik),
        ]
    )

    satirlar = []
    for ses, _ in sesler:
        satirlar.append(f"file '{ses.as_posix()}'")
        satirlar.append(f"file '{sessizlik.as_posix()}'")
    ses_listesi.write_text("\n".join(satirlar), encoding="utf-8")

    birlesik_ses = klasor / "anlatim.m4a"
    _calistir(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(ses_listesi),
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            str(birlesik_ses),
        ]
    )

    kare_listesi = klasor / "kareler.txt"
    satirlar = []
    for kare, (_, sure) in zip(kareler, sesler):
        satirlar.append(f"file '{kare.as_posix()}'")
        satirlar.append(f"duration {sure + bosluk:.3f}")
    # concat demuxer son karenin süresini yok sayıyor; dosya iki kez yazılmazsa
    # son sahne bir karelik görünüp kayboluyor.
    satirlar.append(f"file '{kareler[-1].as_posix()}'")
    kare_listesi.write_text("\n".join(satirlar), encoding="utf-8")

    hedef.parent.mkdir(parents=True, exist_ok=True)
    _calistir(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(kare_listesi),
            "-i", str(birlesik_ses),
            "-c:v", "libx264",
            "-profile:v", "high",
            "-pix_fmt", "yuv420p",
            "-r", str(KARE_HIZI),
            # Yavaş kamera gezinmesi. Sabit bir görüntüde Reels izleyicisi
            # kaydırıyor; aynı görüntü hafifçe hareket ettiğinde kalıyor.
            # Kareler zaten %10 büyük çizildiği için burada büyütme yok,
            # yalnızca kırpma — yazı bulanıklaşmıyor.
            "-vf", (
                f"scale={CIZIM_GENISLIK}:{CIZIM_YUKSEKLIK},"
                f"crop={GENISLIK}:{YUKSEKLIK}:"
                f"'(in_w-{GENISLIK})/2+sin(t/7)*{GEZINME_X}':"
                f"'(in_h-{YUKSEKLIK})/2+cos(t/9)*{GEZINME_Y}'"
            ),
            "-c:a", "aac", "-b:a", "128k",
            # Ses bitince video da bitsin: kare listesi birkaç yüz milisaniye
            # uzun kalabiliyor ve sonda donmuş bir kare kalıyor.
            "-shortest",
            "-movflags", "+faststart",
            str(hedef),
        ]
    )

    if not hedef.exists() or hedef.stat().st_size < 10_000:
        raise KurguHatasi("Video üretildi ama dosya boş görünüyor.")
    return hedef
