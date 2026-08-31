"""Uçtan uca akış: konu seçimi → senaryo → denetim → ses → video → QA → yayın.

Sistem günde **üç** Reels üretiyor ve üçü birbirinden bağımsız: birinin
senaryosu denetimden geçmezse ya da render'ı bozulursa diğer ikisi yine
üretiliyor ve yayınlanıyor. Otomasyonun en sık öldüğü yer bu — tek bir hata
bütün günü boşa çıkarıyor.

Adımlar ve her birinin neden ayrı bir aşama olduğu:

  1. **Konu** — hafızaya soruluyor: bu konu son günlerde anlatıldı mı. Aynı
     çifti iki gün üst üste paylaşmak, hesabı takip eden için tekrar.
  2. **Senaryo** — hikâye kuruluyor (`icerik.py`).
  3. **Denetim** — senaryo yayına uygun mu (`metin.senaryo_kontrol`). Boş
     sahne, çok uzun cümle, tık tuzağı, eksik çağrı burada yakalanıyor.
  4. **Ses** — sahne sahne, kelime zamanlamalarıyla (`seslendirme.py`).
  5. **Video** — kareler ffmpeg'e boru üzerinden (`animasyon.py`, `kurgu.py`).
  6. **QA** — dosya gerçekten izlenebilir mi (`kalite.py`). Bu adım geçmezse
     yayın yapılmıyor; bozuk bir video paylaşmak hiç paylaşmamaktan kötü.
  7. **Yayın** — Supabase'e yükle, Instagram'a ver, hafızaya yaz.

Her adım `log.jsonl` dosyasına yazılıyor. Bir gün bir şey ters gittiğinde
"nerede durdu" sorusunun cevabı klasörün içinde duruyor.

Çıktı düzeni (§ her günün kendi klasörü):

    reels/2026-08-31/reel-01/
        senaryo.json      sahneler, görseller, hedef
        final.mp4         yayına giden video
        kapak.png         akışta görünen kare
        altyazi.srt       zamanlamalı altyazı
        aciklama.txt      Instagram açıklaması (etiketler dâhil)
        etiketler.txt     yalnızca etiketler
        metadata.json     süre, QA sonucu, gönderi kimliği
        log.jsonl         adım adım durum
        ses/              sahne sesleri (ara dosyalar)
"""
from __future__ import annotations

import json
import shutil
import traceback
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .animasyon import Sahneleyici, altyazi_srt, kapak_karesi
from .ayar import KOK, Ayarlar, ayarlari_oku
from .depo import DepoHatasi, sil, yukle
from .hafiza import Hafiza
from .icerik import SIRA, Gonderi, gunun_gonderisi, gunun_verisi
from .instagram import InstagramHatasi, jetonu_tazele, reels_yayinla
from .kalite import denetle
from .kurgu import videoyu_kur
from .metin import senaryo_kontrol
from .seslendirme import sahneleri_seslendir

REELS = KOK / "reels"
HAFIZA_YOLU = REELS / "gecmis.json"

# Günün üç paylaşımı sırada bu kadar kaydırılıyor. Üçü de farklı format ve
# üçü farklı sebeple siteye gönderiyor: günlük veri, ilişki, açıklayıcı bilgi.
GUNLUK_SLOTLAR = (0, 1, 3)

# Bir slot düştüğünde hangi formata geçileceği — tercih sırasıyla.
#
# Eskiden sıradaki formata geçiliyordu ve o sıra SIRA listesinin kendisiydi;
# sonuç olarak günün üç videosundan biri sık sık "doğum haritası nedir" gibi
# soyut bir anlatım oluyordu. O format doğru bilgi veriyor ama akışta duran
# kişiye kendisiyle ilgili bir şey söylemiyor.
#
# İzleyicinin kendini aradığı iki konu var: kendi burcu ve iki burcun uyumu.
# Sıra bu yüzden önce onları deniyor; anlatıcı formatlar en sona kalıyor.
YEDEK_SIRA_ADLARI = (
    "burc_uyumu",
    "tek_burc",
    "gunun_burclari",
    "yukselen",
    "dogum_haritasi",
)


class UretimHatasi(RuntimeError):
    pass


def _yaz(yol: Path, metin: str) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(metin, encoding="utf-8")


class Gunluk:
    """Bir üretimin adım adım kaydı.

    Ekrana yazılan satır insan için, dosyaya yazılan satır sonrası için:
    hangi adımda ne kadar sürdü, nerede durdu.
    """

    def __init__(self, yol: Path) -> None:
        self.yol = yol
        self.yol.parent.mkdir(parents=True, exist_ok=True)

    def __call__(self, adim: str, **ayrinti) -> None:
        kayit = {"an": datetime.now().isoformat(timespec="seconds"), "adim": adim}
        kayit.update(ayrinti)
        with self.yol.open("a", encoding="utf-8") as dosya:
            dosya.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        ek = " · ".join(f"{a}={d}" for a, d in ayrinti.items() if a != "iz")
        print(f"  · {adim}{' — ' + ek if ek else ''}")


def _tam_aciklama(gonderi: Gonderi) -> str:
    etiketler = " ".join(f"#{etiket}" for etiket in gonderi.etiketler)
    return f"{gonderi.aciklama}\n\n{etiketler}"


def _klasor(tarih: str, slot: int) -> Path:
    return REELS / tarih / f"reel-{slot:02d}"


def uret(
    gun: str | None = None,
    format_zorla: str | None = None,
    yayinla: bool = True,
    ayarlar: Ayarlar | None = None,
    kaydir: int = 0,
    slot: int | None = None,
    veri: dict | None = None,
    hafiza: Hafiza | None = None,
) -> dict:
    """Tek bir Reels üretir ve istenirse yayınlar."""
    ayarlar = ayarlar or ayarlari_oku()
    hafiza = hafiza or Hafiza(HAFIZA_YOLU)
    veri = veri or gunun_verisi(ayarlar, gun)

    gonderi = gunun_gonderisi(veri, format_zorla, kaydir)
    if slot is None:
        slot = GUNLUK_SLOTLAR.index(kaydir) + 1 if kaydir in GUNLUK_SLOTLAR else 1

    sonuc: dict = {
        "format": gonderi.format,
        "tarih": gonderi.tarih,
        "slot": slot,
        "baslik": gonderi.baslik,
        "yayinlandi": False,
    }

    # Aynı format o gün paylaşıldıysa üretime hiç başlanmıyor: kırk saniye
    # ve seslendirme kredisi boşa gitmesin.
    onceki = hafiza.paylasildi_mi(gonderi.tarih, gonderi.format)
    if yayinla and onceki:
        print(f"· {gonderi.format} bugün zaten paylaşıldı (gönderi {onceki}).")
        sonuc["not"] = "bugun_zaten_paylasildi"
        sonuc["gonderi_id"] = onceki
        return sonuc

    klasor = _klasor(gonderi.tarih, slot)
    if klasor.exists():
        shutil.rmtree(klasor)
    ses_klasoru = klasor / "ses"
    ses_klasoru.mkdir(parents=True, exist_ok=True)

    kayit = Gunluk(klasor / "log.jsonl")
    kayit("baslatildi", format=gonderi.format, slot=slot, sahne=len(gonderi.sahneler))

    # -- 1. Konu hafızada var mı ------------------------------
    tekrar = hafiza.cok_benziyor(gonderi.tarih, gonderi.konu, gonderi.sahne_metinleri)
    if tekrar:
        # Uyarı; üretim durmuyor. Sıradaki formata geçmek çağıranın işi ve
        # `gunun_uclusu` bunu yapıyor. Tek başına çalıştırılan bir üretimin
        # tekrar diye iptal edilmesi, elle deneme yapmayı imkânsız kılardı.
        kayit("tekrar_uyarisi", sebep=tekrar)
        sonuc["tekrar"] = tekrar

    # -- 2. Senaryo denetimi ----------------------------------
    sorunlar = senaryo_kontrol(gonderi.sahne_metinleri)
    if sorunlar:
        kayit("senaryo_reddedildi", sorunlar=sorunlar)
        _yaz(klasor / "hata.txt", "Senaryo denetimden geçmedi:\n- " + "\n- ".join(sorunlar))
        raise UretimHatasi("Senaryo denetimden geçmedi: " + "; ".join(sorunlar))
    kayit("senaryo_dogrulandi")

    _yaz(
        klasor / "senaryo.json",
        json.dumps(
            {
                "format": gonderi.format,
                "tarih": gonderi.tarih,
                "baslik": gonderi.baslik,
                "kategori": gonderi.kategori,
                "konu": gonderi.konu,
                "hedef": gonderi.hedef,
                "sahneler": [asdict(s) for s in gonderi.sahneler],
            },
            ensure_ascii=False,
            indent=2,
        ),
    )

    # -- 3. Ses -----------------------------------------------
    # Ses önce: altyazı kelime kelime sese kilitleniyor, yani kareler
    # seslendirme yapılmadan çizilemiyor.
    sesler = sahneleri_seslendir(gonderi.sahneler, ayarlar, ses_klasoru)
    kelime = sum(len(s.kelimeler) for s in sesler)
    kayit(
        "ses_uretildi",
        saniye=round(sum(s.sure for s in sesler), 1),
        kelime=kelime,
        saglayici="elevenlabs" if ayarlar.elevenlabs_anahtar else "edge-tts",
    )

    # -- 4. Video ---------------------------------------------
    sahneleyici = Sahneleyici(gonderi.sahneler, sesler)
    kapak_yolu = klasor / "kapak.png"
    kapak_karesi(sahneleyici).save(kapak_yolu, "PNG")
    _yaz(klasor / "altyazi.srt", altyazi_srt(sahneleyici))

    video = videoyu_kur(sahneleyici, sesler, ses_klasoru, klasor / "final.mp4")
    kayit(
        "video_uretildi",
        saniye=round(sahneleyici.toplam, 1),
        mb=round(video.stat().st_size / 1_000_000, 1),
    )

    aciklama = _tam_aciklama(gonderi)
    _yaz(klasor / "aciklama.txt", aciklama)
    _yaz(klasor / "etiketler.txt", " ".join(f"#{e}" for e in gonderi.etiketler))

    # -- 5. Kalite denetimi -----------------------------------
    qa = denetle(video, sahneleyici.toplam)
    kayit("kalite_denetimi", sorun=len(qa), ayrinti=qa or None)

    sonuc.update(
        {
            "video": str(video),
            "kapak": str(kapak_yolu),
            "klasor": str(klasor),
            "sure_sn": round(sahneleyici.toplam, 1),
            "qa": qa,
        }
    )

    def _metadata(ek: dict | None = None) -> None:
        govde = dict(sonuc)
        govde.update(ek or {})
        govde["uretim"] = datetime.now().isoformat(timespec="seconds")
        govde["aciklama"] = aciklama
        _yaz(klasor / "metadata.json", json.dumps(govde, ensure_ascii=False, indent=2))

    if qa:
        _yaz(klasor / "hata.txt", "Kalite denetimi:\n- " + "\n- ".join(qa))
        _metadata({"not": "kalite_denetimi_gecemedi"})
        raise UretimHatasi("Kalite denetimi geçilemedi: " + "; ".join(qa))

    if not yayinla:
        kayit("yayin_atlandi")
        _metadata({"not": "yayin_istenmedi"})
        return sonuc

    if not ayarlar.instagram_hazir:
        kayit("yayin_yok", sebep="instagram_yapilandirilmamis")
        _metadata({"not": "instagram_yapilandirilmamis"})
        return sonuc

    if not ayarlar.depo_hazir:
        kayit("yayin_yok", sebep="depo_yapilandirilmamis")
        _metadata({"not": "depo_yapilandirilmamis"})
        return sonuc

    # -- 6. Yayın ---------------------------------------------
    # Jeton 60 günlük; yenilenmesi gereken tek yer sistemin düzenli çalıştığı
    # yer. Eşiğe gelmediyse ağa hiç gidilmiyor.
    ayarlar = jetonu_tazele(ayarlar)

    ad = f"{gonderi.tarih}-{gonderi.format}.mp4"
    kapak_adi = f"{gonderi.tarih}-{gonderi.format}-kapak.png"
    try:
        video_url = yukle(video, ad, ayarlar)
        kapak_url = yukle(kapak_yolu, kapak_adi, ayarlar)
        kayit("yuklendi")
        gonderi_id = reels_yayinla(video_url, aciklama, ayarlar, kapak_url)
    except (DepoHatasi, InstagramHatasi) as hata:
        kayit("yayin_basarisiz", hata=str(hata)[:200])
        _yaz(klasor / "hata.txt", str(hata))
        sonuc["hata"] = str(hata)
        _metadata()
        return sonuc

    # Meta videoyu ve kapağı kendi tarafına kopyaladı (yayın çağrısı ancak
    # container FINISHED olduktan sonra yapılıyor); bizim kopyaların durmasına
    # gerek yok. Günde üç paylaşımla kova yılda bin dosyaya çıkardı.
    sil(ad, ayarlar)
    sil(kapak_adi, ayarlar)

    hafiza.kaydet(
        gonderi.tarih,
        gonderi.format,
        gonderi.konu,
        gonderi.baslik,
        gonderi.sahne_metinleri,
        str(gonderi_id),
    )
    kayit("yayinlandi", gonderi=str(gonderi_id))
    sonuc["yayinlandi"] = True
    sonuc["gonderi_id"] = gonderi_id
    _metadata()
    return sonuc


def gunun_uclusu(
    gun: str | None = None,
    yayinla: bool = True,
    ayarlar: Ayarlar | None = None,
) -> list[dict]:
    """Günün üç Reels'ini üretir. Biri düşerse diğerleri devam eder.

    Üç video üç farklı formattan geliyor ve bir konu hafızada tekrar olarak
    işaretlenirse sıradaki format deneniyor: aynı gün birbirinin kopyası üç
    video çıkmasın.
    """
    ayarlar = ayarlar or ayarlari_oku()
    hafiza = Hafiza(HAFIZA_YOLU)
    veri = gunun_verisi(ayarlar, gun)

    sonuclar: list[dict] = []
    kullanilan: set[str] = set()

    for slot, kaydirma in enumerate(GUNLUK_SLOTLAR, start=1):
        # Slot için sırayla formatlar deneniyor: hafızada tekrar diye
        # işaretlenen ya da bu gün zaten kullanılmış olan atlanıyor.
        yedekler = [SIRA.index(ad) for ad in YEDEK_SIRA_ADLARI if ad in SIRA]
        denenecek = [kaydirma] + [k for k in yedekler if k != kaydirma]
        for aday in denenecek:
            gonderi_format = gunun_gonderisi(veri, None, aday).format
            if gonderi_format in kullanilan:
                continue
            print(f"\n── Reel {slot}/3 · {gonderi_format}")
            try:
                sonuc = uret(
                    gun=gun,
                    yayinla=yayinla,
                    ayarlar=ayarlar,
                    kaydir=aday,
                    slot=slot,
                    veri=veri,
                    hafiza=hafiza,
                )
            except Exception as hata:  # noqa: BLE001 — bir reel diğerlerini düşürmemeli
                print(f"  · BAŞARISIZ: {hata}")
                sonuclar.append(
                    {
                        "slot": slot,
                        "format": gonderi_format,
                        "yayinlandi": False,
                        "hata": str(hata),
                        "iz": traceback.format_exc(limit=3),
                    }
                )
                kullanilan.add(gonderi_format)
                break

            kullanilan.add(gonderi_format)
            sonuclar.append(sonuc)
            break

    return sonuclar
