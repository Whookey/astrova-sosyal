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
from .animasyon import Sahneleyici, kapak_karesi
from .icerik import Gonderi, gunun_gonderisi, gunun_verisi
from .instagram import InstagramHatasi, jetonu_tazele, reels_yayinla
from .kurgu import videoyu_kur
from .seslendirme import sahneleri_seslendir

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
    kaydir: int = 0,
) -> dict:
    ayarlar = ayarlar or ayarlari_oku()

    veri = gunun_verisi(ayarlar, gun)
    gonderi = gunun_gonderisi(veri, format_zorla, kaydir)

    # Klasör adında format da var: günde iki paylaşım yapılırken ikincisi
    # birincinin dosyalarını siliyordu.
    klasor = CIKTI / f"{gonderi.tarih}-{gonderi.format}"
    if klasor.exists():
        shutil.rmtree(klasor)
    calisma = klasor / "calisma"
    calisma.mkdir(parents=True, exist_ok=True)

    print(f"· Format: {gonderi.format} · {len(gonderi.sahneler)} sahne")

    # Ses önce: animasyondaki altyazı kelime kelime sese kilitleniyor, yani
    # kareler seslendirme yapılmadan çizilemiyor.
    sesler = sahneleri_seslendir(gonderi.sahneler, ayarlar, calisma)
    toplam = sum(ses.sure for ses in sesler)
    kelime = sum(len(ses.kelimeler) for ses in sesler)
    print(f"· Seslendirme tamam — {toplam:.1f} sn, {kelime} kelime zamanlandı")

    sahneleyici = Sahneleyici(gonderi.sahneler, sesler)

    # Kapak videonun kendi karesinden alınıyor. Ayrı tasarlanan bir kapak,
    # akışta görünen kare ile videonun ilk saniyesini birbirinden ayırıyor ve
    # tıklayan kişi beklediğinden başka bir şey görüyordu.
    kapak_yolu = klasor / "kapak.png"
    kapak_karesi(sahneleyici).save(kapak_yolu, "PNG")

    video = videoyu_kur(sahneleyici, sesler, calisma, klasor / "reel.mp4")
    print(
        f"· Video hazır — {sahneleyici.toplam:.1f} sn, "
        f"{video.stat().st_size / 1_000_000:.1f} MB"
    )

    aciklama = _tam_aciklama(gonderi)
    _yaz(klasor / "aciklama.txt", aciklama)
    _yaz(
        klasor / "gonderi.json",
        json.dumps(
            {
                "format": gonderi.format,
                "tarih": gonderi.tarih,
                "hedef": gonderi.hedef,
                "sure_sn": round(sahneleyici.toplam, 1),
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
        "sure_sn": round(sahneleyici.toplam, 1),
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
