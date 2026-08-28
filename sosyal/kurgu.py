"""Kareler + ses → Instagram Reels videosu.

Kareler diske yazılmıyor: `Sahneleyici` her kareyi üretiyor ve ham piksel
olarak ffmpeg'in girdisine yazılıyor. Kırk beş saniyelik bir video 1350 kare
eder; bunları PNG olarak yazıp geri okumak birkaç gigabayt disk işi ve
dakikalar demek, üstelik sonuç aynı.

Instagram'ın Reels için kabul ettiği biçim dar: H.264 yüksek profil, AAC ses,
MP4 kabı, dikey 9:16. Bunların dışındaki bir dosya yükleme sırasında değil,
işlemenin ortasında "ERROR" durumuna düşüyor ve sebebi söylenmiyor — o yüzden
parametreler burada sabit.
"""
from __future__ import annotations

import subprocess
import threading
from pathlib import Path

from .animasyon import BOSLUK_SN, Sahneleyici
from .ayar import GENISLIK, KARE_HIZI, YUKSEKLIK
from .seslendirme import Seslendirme


class KurguHatasi(RuntimeError):
    pass


def _calistir(komut: list[str]) -> None:
    sonuc = subprocess.run(komut, capture_output=True, text=True)
    if sonuc.returncode != 0:
        kuyruk = "\n".join(sonuc.stderr.strip().splitlines()[-12:])
        raise KurguHatasi(f"ffmpeg başarısız:\n{kuyruk}")


def _anlatimi_birlestir(sesler: list[Seslendirme], klasor: Path) -> Path:
    """Sahne seslerini aralarına nefes payı koyarak tek parçaya çevirir."""
    sessizlik = klasor / "sessizlik.mp3"
    _calistir(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", "anullsrc=r=44100:cl=mono",
            "-t", str(BOSLUK_SN), "-q:a", "9", str(sessizlik),
        ]
    )

    satirlar: list[str] = []
    for ses in sesler:
        satirlar.append(f"file '{ses.yol.as_posix()}'")
        satirlar.append(f"file '{sessizlik.as_posix()}'")
    liste = klasor / "sesler.txt"
    liste.write_text("\n".join(satirlar), encoding="utf-8")

    birlesik = klasor / "anlatim.m4a"
    _calistir(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(liste),
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
            str(birlesik),
        ]
    )
    return birlesik


def videoyu_kur(
    sahneleyici: Sahneleyici,
    sesler: list[Seslendirme],
    klasor: Path,
    hedef: Path,
) -> Path:
    klasor.mkdir(parents=True, exist_ok=True)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    anlatim = _anlatimi_birlestir(sesler, klasor)

    komut = [
        "ffmpeg", "-y",
        # Sessiz çalışmak zorunda. ffmpeg ilerleme satırlarını stderr'e
        # yazıyor; stderr bir boruysa ve kimse okumuyorsa boru doluyor,
        # ffmpeg yazamadığı için bloke oluyor ve bloke olduğu an girdiyi de
        # okumayı bırakıyor. Biz de kare yazmaya çalıştığımız için iki taraf
        # birbirini bekliyor: video hiç bitmiyor, hata da vermiyor.
        "-hide_banner", "-nostats", "-loglevel", "error",
        # Kareler boru üzerinden ham geliyor: ffmpeg'in çözmesi gereken bir
        # şey yok, bu yüzden biçimi burada tarif etmek zorundayız.
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{GENISLIK}x{YUKSEKLIK}", "-r", str(KARE_HIZI),
        "-i", "-",
        "-i", str(anlatim),
        "-c:v", "libx264",
        "-profile:v", "high",
        "-preset", "medium",
        # Yazı ağırlıklı bir videoda düşük CRF gözle görülür fark yapıyor:
        # kenarlarda oluşan blok gürültüsü içeriği ucuz gösteriyor.
        "-crf", "19",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        str(hedef),
    ]

    surec = subprocess.Popen(komut, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    # stderr'i ayrı bir iplikte boşaltmak, susturmanın üstüne ikinci bir
    # emniyet: gerçek bir hata çıktığında ffmpeg yine yazacak ve o yazı yine
    # boruyu doldurabilecek.
    hata_parcalari: list[bytes] = []

    def _stderr_oku() -> None:
        if surec.stderr:
            hata_parcalari.append(surec.stderr.read())

    okuyucu = threading.Thread(target=_stderr_oku, daemon=True)
    okuyucu.start()

    try:
        for kare in sahneleyici.kareler():
            surec.stdin.write(kare.tobytes())
    except BrokenPipeError:
        pass  # ffmpeg düştü; asıl sebep stderr'de.
    finally:
        if surec.stdin:
            surec.stdin.close()

    surec.wait()
    okuyucu.join(timeout=10)

    if surec.returncode != 0:
        metin = b"".join(hata_parcalari).decode("utf-8", "replace").strip()
        kuyruk = "\n".join(metin.splitlines()[-12:])
        raise KurguHatasi(f"ffmpeg başarısız:\n{kuyruk}")

    if not hedef.exists() or hedef.stat().st_size < 10_000:
        raise KurguHatasi("Video üretildi ama dosya boş görünüyor.")
    return hedef
