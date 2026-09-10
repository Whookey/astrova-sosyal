"""Uçtan uca akış: konu seçimi → senaryo → denetim → ses → video → QA → yayın.

Sistem günde **üç** Reels üretiyor ve üçü birbirinden bağımsız: birinin
senaryosu denetimden geçmezse ya da render'ı bozulursa diğer ikisi yine
üretiliyor ve yayınlanıyor. Otomasyonun en sık öldüğü yer bu — tek bir hata
bütün günü boşa çıkarıyor.

Adımlar ve her birinin neden ayrı bir aşama olduğu:

  1. **Plan** — günün hangi slotunda hangi format, hangi amaçla ve hangi
     varyantla üretilecek (`plan.py`). Üç slot üç ayrı süreçte çalıştığı için
     plan diske yazılıyor; üçü de aynı kararı okuyor.
  2. **Senaryo** — hikâye kuruluyor (`icerik.py`), kanca ve çağrı seçiliyor.
  3. **Kimlik** — videonun ölçüm kimliği ve hedefi (`kimlik.py`): content_id,
     UTM'li adres, varyant alanları.
  4. **Denetim** — senaryo yayına uygun mu (`metin.senaryo_kontrol` ve
     `kalite.senaryo_denetle`). Boş sahne, çok uzun cümle, tık tuzağı, eksik
     ya da yanlış yerdeki çağrı burada yakalanıyor.
  5. **Ses** — sahne sahne, kelime zamanlamalarıyla (`seslendirme.py`).
  6. **Kurgu denetimi** — altyazı güvenli alanda mı, ses ile altyazı uyuşuyor
     mu, kanca ilk saniyelerde bitiyor mu (`kalite.kurgu_denetle`). Render'dan
     **önce**: taşan bir altyazıyı render sonrası bulmak, o süreyi iki kez
     harcamak demek.
  7. **Video** — kareler ffmpeg'e boru üzerinden (`animasyon.py`, `kurgu.py`).
  8. **QA** — dosya gerçekten izlenebilir mi (`kalite.denetle`). Bu adım
     geçmezse yayın yapılmıyor; bozuk bir video paylaşmak hiç paylaşmamaktan
     kötü.
  9. **Yayın** — Supabase'e yükle, Instagram'a ver, hafızaya ve ölçüm
     defterine yaz.

Ölçüm ayrı bir akış: `olculeri_guncelle` yayımlanmış videoların Instagram
ölçülerini topluyor (`performans.py`), `firsatlari_guncelle` yorumlardan konu
fırsatı çıkarıyor (`yorumlar.py`). İkisi de bir sonraki günün planını
besliyor — sistemin öğrenme halkası burada kapanıyor.

Her adım `log.jsonl` dosyasına yazılıyor. Bir gün bir şey ters gittiğinde
"nerede durdu" sorusunun cevabı klasörün içinde duruyor.

Çıktı düzeni (§ her günün kendi klasörü):

    reels/2026-08-31/plan.json        günün üç slotunun kararı ve sebepleri
    reels/2026-08-31/reel-01/
        senaryo.json      sahneler, görseller, hedef, kimlik
        final.mp4         yayına giden video
        kapak.png         akışta görünen kare
        altyazi.srt       zamanlamalı altyazı
        aciklama.txt      Instagram açıklaması (etiketler dâhil)
        etiketler.txt     yalnızca etiketler
        metadata.json     süre, QA sonucu, gönderi kimliği, ölçüm kimliği
        log.jsonl         adım adım durum
        ses/              sahne sesleri (ara dosyalar)
    reels/gecmis.json        içerik hafızası (ne anlatıldı)
    reels/performans.json    ölçüm defteri (ne getirdi)
    reels/kimlikler.jsonl    yayımlanan her videonun ölçüm kimliği
    reels/firsatlar.json     yorumlardan çıkan konu fırsatları
"""
from __future__ import annotations

import json
import shutil
import traceback
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path

from .animasyon import Sahneleyici, altyazi_srt, kapak_karesi
from .ayar import KOK, Ayarlar, ayarlari_oku
from .depo import DepoHatasi, sil, yukle
from .hafiza import Hafiza
from .icerik import (
    FORMAT_AMACLARI,
    Baglam,
    Gonderi,
    gun_sayisi,
    gunun_gonderisi,
    gunun_verisi,
)
from .instagram import InstagramHatasi, jetonu_tazele, reels_yayinla
from .kalite import denetle, kurgu_denetle, senaryo_denetle
from .kimlik import ERISIM, kimlik_kur, uygulamaya_mi, uzunluk_kademesi
from .kurgu import videoyu_kur
from .metin import senaryo_kontrol
from .performans import PerformansDefteri
from .plan import PlanSatiri, gunun_plani, slot_satiri
from .seslendirme import sahneleri_seslendir
from .yorumlar import firsatlari_oku, firsatlari_topla

REELS = KOK / "reels"
HAFIZA_YOLU = REELS / "gecmis.json"
PERFORMANS_YOLU = REELS / "performans.json"
SITE_OLCULERI_YOLU = REELS / "site-olculeri.json"
# Ölçüm defteri: yayımlanan her videonun kimliği tek satır olarak buraya da
# ekleniyor. `metadata.json` klasörün içinde duruyor ve klasör silinebiliyor;
# bu dosya bütün geçmişi tek yerde tutuyor ve tabloya aktarılabiliyor.
KIMLIK_DEFTERI = REELS / "kimlikler.jsonl"
# Yorumlardan çıkan konu fırsatları (§18).
FIRSAT_YOLU = REELS / "firsatlar.json"

# Günün üç paylaşımı sırada bu kadar kaydırılıyor. Üçü de farklı format ve
# üçü farklı sebeple siteye gönderiyor: günlük veri, ilişki, açıklayıcı bilgi.
GUNLUK_SLOTLAR = (0, 1, 3)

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


def _deftere_yaz(kimlik: dict) -> None:
    """Kimliği ölçüm defterine ekler. Yazılamazsa üretim durmuyor."""
    try:
        KIMLIK_DEFTERI.parent.mkdir(parents=True, exist_ok=True)
        with KIMLIK_DEFTERI.open("a", encoding="utf-8") as dosya:
            dosya.write(json.dumps(kimlik, ensure_ascii=False) + "\n")
    except OSError:
        pass


def uret(
    gun: str | None = None,
    format_zorla: str | None = None,
    yayinla: bool = True,
    ayarlar: Ayarlar | None = None,
    kaydir: int = 0,
    slot: int | None = None,
    veri: dict | None = None,
    hafiza: Hafiza | None = None,
    plan_satiri: PlanSatiri | None = None,
    defter: PerformansDefteri | None = None,
) -> dict:
    """Tek bir Reels üretir ve istenirse yayınlar.

    Format kararı artık günün planından geliyor (`plan.py`): `--kaydir`
    günün kaçıncı slotu olduğunu söylüyor, hangi formatın üretileceğini
    değil. `--format` ile elle üretimde plan hiç okunmuyor — deneme yapmak
    planı bozmamalı.
    """
    ayarlar = ayarlar or ayarlari_oku()
    hafiza = hafiza or Hafiza(HAFIZA_YOLU)
    veri = veri or gunun_verisi(ayarlar, gun)
    tarih = veri["date"]

    if slot is None:
        slot = GUNLUK_SLOTLAR.index(kaydir) + 1 if kaydir in GUNLUK_SLOTLAR else 1

    defter = defter or PerformansDefteri(PERFORMANS_YOLU)
    if plan_satiri is None and not format_zorla:
        plan_satiri = slot_satiri(
            gunun_plani(
                REELS, tarih, veri, hafiza, defter,
                firsatlar=firsatlari_oku(FIRSAT_YOLU),
            ),
            slot,
        )

    if plan_satiri is not None and not format_zorla:
        ctx = plan_satiri.baglam(tarih, hafiza)
        secim = plan_satiri.format
        plan_sebepleri = plan_satiri.sebepler
    else:
        # Elle üretim: plan yok, varyantlar tarihten türüyor.
        ctx = Baglam(
            tarih=tarih,
            slot=slot,
            tohum=gun_sayisi(tarih) + slot,
            amac=FORMAT_AMACLARI.get(format_zorla or "", (ERISIM,))[0],
            kullanilmis_kanca=hafiza.kullanilmis("hook_variant", tarih),
            kullanilmis_cagri=hafiza.kullanilmis("cta_variant", tarih),
        )
        secim = format_zorla
        plan_sebepleri = []

    # Bu videonun uygulamaya mı siteye mi göndereceği.
    #
    # `veri` üzerinden geçiyor çünkü hedefi seçen `hedef_sec` zaten onu
    # okuyor ve dokuz format fonksiyonunun her birine ayrı bir parametre
    # eklemek, aynı kararı dokuz yerde taşımak olurdu.
    veri["uygulama"] = ayarlar.uygulama
    veri["uygulamaya"] = uygulamaya_mi(ctx.amac, gun_sayisi(tarih))

    gonderi = gunun_gonderisi(veri, secim, 0 if plan_satiri else kaydir, ctx=ctx)

    kimlik = kimlik_kur(
        tarih=gonderi.tarih,
        slot=slot,
        format_=gonderi.format,
        konu=gonderi.konu,
        amac=gonderi.amac,
        hedef=gonderi.hedef_nesnesi,
        varyantlar={
            "kanca": gonderi.kanca_kimlik,
            "kanca_kategori": gonderi.kanca_kategori,
            "cagri": gonderi.cagri_kimlik,
            "aciklama": gonderi.aciklama_varyanti,
            "gorsel": gonderi.gorsel_varyanti,
            "uzunluk": gonderi.uzunluk,
        },
        seri=gonderi.seri,
    )

    sonuc: dict = {
        "format": gonderi.format,
        "tarih": gonderi.tarih,
        "slot": slot,
        "baslik": gonderi.baslik,
        "amac": gonderi.amac,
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
    kayit(
        "baslatildi",
        format=gonderi.format,
        slot=slot,
        amac=gonderi.amac,
        sahne=len(gonderi.sahneler),
        kanca=gonderi.kanca_kimlik,
    )
    for sebep in plan_sebepleri:
        kayit("plan_karari", sebep=sebep)

    # -- 1. Konu hafızada var mı ------------------------------
    tekrar = hafiza.cok_benziyor(gonderi.tarih, gonderi.konu, gonderi.sahne_metinleri)
    if tekrar:
        # Uyarı; üretim durmuyor. Sıradaki formata geçmek çağıranın işi ve
        # `gunun_uclusu` bunu yapıyor. Tek başına çalıştırılan bir üretimin
        # tekrar diye iptal edilmesi, elle deneme yapmayı imkânsız kılardı.
        kayit("tekrar_uyarisi", sebep=tekrar)
        sonuc["tekrar"] = tekrar

    # -- 2. Senaryo denetimi ----------------------------------
    sorunlar = senaryo_kontrol(gonderi.sahne_metinleri, gonderi.cagri_turu)
    sorunlar += senaryo_denetle(gonderi)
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
                "kimlik": kimlik.sozluk(),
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

    # Kurgu denetimi render'dan önce: taşan bir altyazıyı üç dakikalık
    # render'dan sonra bulmak, o üç dakikayı iki kez harcamak demek.
    kurgu_sorunlari = kurgu_denetle(sahneleyici, gonderi)
    if kurgu_sorunlari:
        kayit("kurgu_reddedildi", sorunlar=kurgu_sorunlari)
        _yaz(
            klasor / "hata.txt",
            "Kurgu denetimden geçmedi:\n- " + "\n- ".join(kurgu_sorunlari),
        )
        raise UretimHatasi("Kurgu denetimden geçmedi: " + "; ".join(kurgu_sorunlari))
    kayit("kurgu_dogrulandi")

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

    kimlik.sure_sn = round(sahneleyici.toplam, 1)
    kimlik.uzunluk_kademesi = uzunluk_kademesi(sahneleyici.toplam)

    sonuc.update(
        {
            "video": str(video),
            "kapak": str(kapak_yolu),
            "klasor": str(klasor),
            "sure_sn": kimlik.sure_sn,
            "qa": qa,
            "icerik_id": kimlik.icerik_id,
            "hedef": kimlik.hedef_adresi,
            "olculu_adres": kimlik.olculu_adres,
        }
    )

    def _metadata(ek: dict | None = None) -> None:
        govde = dict(sonuc)
        govde.update(ek or {})
        govde["uretim"] = datetime.now().isoformat(timespec="seconds")
        govde["aciklama"] = aciklama
        govde["kimlik"] = kimlik.sozluk()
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

    kimlik.yayinlandi_mi = True
    kimlik.gonderi_id = str(gonderi_id)

    hafiza.kaydet(
        gonderi.tarih,
        gonderi.format,
        gonderi.konu,
        gonderi.baslik,
        gonderi.sahne_metinleri,
        str(gonderi_id),
        kimlik.sozluk(),
    )
    _deftere_yaz(kimlik.sozluk())
    kayit("yayinlandi", gonderi=str(gonderi_id), icerik=kimlik.icerik_id)
    sonuc["yayinlandi"] = True
    sonuc["gonderi_id"] = gonderi_id
    _metadata()
    return sonuc


def gunun_uclusu(
    gun: str | None = None,
    yayinla: bool = True,
    ayarlar: Ayarlar | None = None,
    son_slot: int | None = None,
) -> list[dict]:
    """Günün üç Reels'ini üretir. Biri düşerse diğerleri devam eder.

    Formatlar günün planından geliyor (`plan.py`): üç video üç ayrı amaç
    öbeğinden ve üçü de farklı format. Bir slot düşerse plandaki yedek
    formatlar sırayla deneniyor — bir gün üç video yerine iki video çıkması,
    üçüncü slotu boş bırakmaktan iyi.

    `son_slot` verilirse yalnızca o slota kadar (dâhil) denenir — akşam
    görevinin henüz gelmemiş sabah slotunu telafi ederken öğleden sonranın
    slotunu da erken paylaşmaması için (bkz. `--telafi`, `kur.bat`).
    """
    ayarlar = ayarlar or ayarlari_oku()
    hafiza = Hafiza(HAFIZA_YOLU)
    defter = PerformansDefteri(PERFORMANS_YOLU)
    veri = gunun_verisi(ayarlar, gun)
    tarih = veri["date"]

    plan = gunun_plani(
        REELS, tarih, veri, hafiza, defter, firsatlar=firsatlari_oku(FIRSAT_YOLU)
    )
    if son_slot is not None:
        plan = [satir for satir in plan if satir.slot <= son_slot]
    sonuclar: list[dict] = []
    kullanilan: set[str] = set()

    for satir in plan:
        denenecek = [satir.format] + [f for f in satir.yedekler if f != satir.format]
        for aday in denenecek:
            if aday in kullanilan:
                continue
            print()
            print(f"── Reel {satir.slot}/{len(plan)} · {aday} · {satir.amac}")
            try:
                sonuc = uret(
                    gun=gun,
                    yayinla=yayinla,
                    ayarlar=ayarlar,
                    slot=satir.slot,
                    veri=veri,
                    hafiza=hafiza,
                    plan_satiri=replace(satir, format=aday),
                    defter=defter,
                )
            except Exception as hata:  # noqa: BLE001 — bir reel diğerlerini düşürmemeli
                print(f"  · BAŞARISIZ: {hata}")
                sonuclar.append(
                    {
                        "slot": satir.slot,
                        "format": aday,
                        "amac": satir.amac,
                        "yayinlandi": False,
                        "hata": str(hata),
                        "iz": traceback.format_exc(limit=3),
                    }
                )
                kullanilan.add(aday)
                break

            kullanilan.add(aday)
            sonuclar.append(sonuc)
            break

    return sonuclar


def olculeri_guncelle(
    ayarlar: Ayarlar | None = None, zorla: bool = False
) -> tuple[dict, PerformansDefteri]:
    """Yayımlanmış videoların ölçülerini toplar ve deftere yazar.

    Günlük üretimden ayrı bir adım: ölçüm bir video üretmiyor, bir sonraki
    videonun kararını değiştiriyor. `calistir.py --performans` ile elle,
    `--hepsi` akışının başında kendiliğinden çalışıyor.
    """
    ayarlar = ayarlar or ayarlari_oku()
    hafiza = Hafiza(HAFIZA_YOLU)
    defter = PerformansDefteri(PERFORMANS_YOLU)
    ozet = defter.guncelle(ayarlar, hafiza.kayitlar, zorla=zorla)
    eklenen = defter.site_olculerini_al(SITE_OLCULERI_YOLU)
    if eklenen:
        ozet["site_kaydi"] = eklenen
    return ozet, defter


def firsatlari_guncelle(ayarlar: Ayarlar | None = None) -> dict:
    """Yorumlardan konu fırsatlarını toplar (§18).

    Ölçümden ayrı bir adım: yorum okumak ayrı bir izin istiyor ve o izin
    yoksa ölçümün de durmaması gerekiyor.
    """
    ayarlar = ayarlar or ayarlari_oku()
    hafiza = Hafiza(HAFIZA_YOLU)
    return firsatlari_topla(ayarlar, hafiza.kayitlar, FIRSAT_YOLU)
