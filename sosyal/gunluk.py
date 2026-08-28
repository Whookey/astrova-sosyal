"""Uçtan uca günlük akış: içerik → görsel → ses → video → yayın.

Sistem iki olgunlukta çalışıyor ve ikisi de tam çalışıyor:

  - Instagram anahtarları yokken video ve açıklama `cikti/<tarih>/` altına
    yazılıyor. Elle yüklemek bir dakika sürüyor ve sistem her gün hazır
    bekliyor.
  - Anahtarlar girildiği anda aynı üretim doğrudan yayına gidiyor, hiçbir şey
    değişmiyor.

Bu ayrım bilerek: Meta'nın kurulumu bir defalık bir insan işi ve o iş
bitmeden sistemin çalışmıyor olması, sistemin hiç kurulmamış olması demek
olurdu.
"""
from __future__ import annotations

import json
import shutil
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .ayar import CIKTI, Ayarlar, ayarlari_oku
from .depo import DepoHatasi, sil, yukle
from .gorsel import kapak, sahne_karesi
from .icerik import Gonderi, gunun_gonderisi, gunun_verisi
from .instagram import InstagramHatasi, jetonu_tazele, reels_yayinla
from .kurgu import videoyu_kur
from .seslendirme import sahneleri_seslendir

KAPAK_BASLIGI = {
    "gunun_burclari": ("BUGÜN\n12 BURÇ", "günün yorumları"),
    "burc_uyumu": ("BURÇ\nUYUMU", "gerçekte ne oluyor?"),
    "yukselen": ("YÜKSELEN\nBURÇ", "güneş burcun seni anlatmıyorsa"),
    "tek_burc": ("GÜNÜN\nBURCU", "bugün senin için"),
    "dogum_haritasi": ("DOĞUM\nHARİTASI", "10 gezegen, 1 tanesi güneş burcun"),
}


def _yaz(yol: Path, metin: str) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(metin, encoding="utf-8")


def _tam_aciklama(gonderi: Gonderi) -> str:
    etiketler = " ".join(f"#{etiket}" for etiket in gonderi.etiketler)
    return f"{gonderi.aciklama}\n\n{etiketler}"


def uret(
    gun: str | None = None,
    format_zorla: str | None = None,
    yayinla: bool = True,
    ayarlar: Ayarlar | None = None,
) -> dict:
    ayarlar = ayarlar or ayarlari_oku()

    veri = gunun_verisi(ayarlar, gun)
    gonderi = gunun_gonderisi(veri, format_zorla)

    klasor = CIKTI / gonderi.tarih
    # Aynı gün tekrar çalıştırıldığında eski yarım dosyalar karışmasın.
    if klasor.exists():
        shutil.rmtree(klasor)
    calisma = klasor / "calisma"
    calisma.mkdir(parents=True, exist_ok=True)

    print(f"· Format: {gonderi.format} · {len(gonderi.sahneler)} sahne")

    kareler = [
        sahne_karesi(sahne, sira, len(gonderi.sahneler), calisma / f"kare-{sira:02d}.png")
        for sira, sahne in enumerate(gonderi.sahneler)
    ]
    baslik, alt = KAPAK_BASLIGI.get(gonderi.format, ("ASTROVA", "astro-va.com"))
    kapak_yolu = kapak(baslik, alt, klasor / "kapak.png")
    print(f"· {len(kareler)} kare çizildi")

    sesler = sahneleri_seslendir(gonderi.sahneler, ayarlar, calisma)
    toplam = sum(sure for _, sure in sesler)
    print(f"· Seslendirme tamam — {toplam:.1f} sn")

    video = videoyu_kur(kareler, sesler, calisma, klasor / "reel.mp4")
    print(f"· Video hazır — {video.stat().st_size / 1_000_000:.1f} MB")

    aciklama = _tam_aciklama(gonderi)
    _yaz(klasor / "aciklama.txt", aciklama)
    _yaz(
        klasor / "gonderi.json",
        json.dumps(
            {
                "format": gonderi.format,
                "tarih": gonderi.tarih,
                "hedef": gonderi.hedef,
                "sure_sn": round(toplam, 1),
                "aciklama": aciklama,
                "sahneler": [asdict(sahne) for sahne in gonderi.sahneler],
                "uretim": datetime.now().isoformat(timespec="seconds"),
            },
            ensure_ascii=False,
            indent=2,
        ),
    )

    sonuc: dict = {
        "format": gonderi.format,
        "tarih": gonderi.tarih,
        "video": str(video),
        "kapak": str(kapak_yolu),
        "sure_sn": round(toplam, 1),
        "yayinlandi": False,
    }

    if not yayinla:
        print("· Yayın atlandı (istenmedi).")
        return sonuc

    if not ayarlar.instagram_hazir:
        print(
            "· Instagram anahtarları yok — video ve açıklama klasörde bekliyor.\n"
            f"  {klasor}"
        )
        sonuc["not"] = "instagram_yapilandirilmamis"
        return sonuc

    if not ayarlar.depo_hazir:
        print(
            "· Supabase yok: Instagram videoyu bir adresten indiriyor, dosya "
            "yüklemesi kabul etmiyor. Video klasörde bekliyor."
        )
        sonuc["not"] = "depo_yapilandirilmamis"
        return sonuc

    # Yayından hemen önce: jeton 60 günlük ve yenilenmesi gereken tek yer
    # sistemin düzenli çalıştığı yer. Eşiğe gelmediyse ağa hiç gidilmiyor.
    ayarlar = jetonu_tazele(ayarlar)

    ad = f"{gonderi.tarih}-{gonderi.format}.mp4"
    kapak_adi = f"{gonderi.tarih}-{gonderi.format}-kapak.png"
    try:
        video_url = yukle(video, ad, ayarlar)
        kapak_url = yukle(kapak_yolu, kapak_adi, ayarlar)
        print("· Yüklendi, Instagram'a veriliyor…")
        gonderi_id = reels_yayinla(video_url, aciklama, ayarlar, kapak_url)
    except (DepoHatasi, InstagramHatasi) as hata:
        # Dosya duruyor: yayın başarısız olduğunda elle yüklemek hâlâ mümkün ve
        # sebebi de burada yazılı.
        print(f"· YAYIN BAŞARISIZ: {hata}")
        _yaz(klasor / "hata.txt", str(hata))
        sonuc["hata"] = str(hata)
        return sonuc

    # Meta videoyu kendi tarafına kopyaladı; bizim kopyanın durmasına gerek yok.
    sil(ad, ayarlar)
    print(f"· Yayınlandı — gönderi {gonderi_id}")
    sonuc["yayinlandi"] = True
    sonuc["gonderi_id"] = gonderi_id
    return sonuc
