"""Sistemin tek giriş noktası.

    python calistir.py                 günün sıradaki slotunu üret ve yayınla
    python calistir.py --hepsi         günün üç Reels'ini birden üret
    python calistir.py --telafi 2      bugün SLOT 2'ye kadar paylaşılmamışı tamamla
    python calistir.py --yayinlama     üret, yayınlama (klasöre yaz)
    python calistir.py --format yukselen
    python calistir.py --gun 2026-09-01
    python calistir.py --dogrula       anahtarlar çalışıyor mu, hesap hangisi
    python calistir.py --plan          günün planını göster (üretmeden)
    python calistir.py --performans    yayımlananların ölçülerini topla
    python calistir.py --yorumlar      yorumlardan konu fırsatı çıkar
    python calistir.py --rapor         sistemin şimdiye kadar öğrendikleri
    python calistir.py --site-olculeri indirilen.csv   GA4 çıktısını al
    python calistir.py --satislar      siteden satış sayılarını çek

Günlük görevler üç ayrı saatte `--kaydir` ile çalışıyor (bkz. kur.bat) ve
`--kaydir` günün kaçıncı slotu olduğunu söylüyor; hangi formatın üretileceğine
günün planı karar veriyor (`sosyal/plan.py`).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Windows konsolu varsayılan olarak cp1254 kullanıyor ve Türkçe çıktı
# okunamaz hâle geliyor. Kodlama burada zorlanıyor ki hata mesajları da
# okunabilsin — bir sistemin en çok okunan çıktısı hata mesajıdır.
for akis in (sys.stdout, sys.stderr):
    try:
        akis.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from sosyal.ayar import ayarlari_oku
from sosyal.gunluk import (
    FIRSAT_YOLU,
    HAFIZA_YOLU,
    PERFORMANS_YOLU,
    REELS,
    SITE_OLCULERI_YOLU,
    firsatlari_guncelle,
    gunun_uclusu,
    olculeri_guncelle,
    uret,
)
from sosyal.hafiza import Hafiza
from sosyal.icerik import URETICILER, gun_sayisi, gunun_verisi
from sosyal.instagram import (
    InstagramHatasi,
    hesabi_dogrula,
    jetonu_tazele,
    yayin_izni_var_mi,
)
from sosyal.kimlik import hedef_sec, uygulamaya_mi
from sosyal.performans import (
    PerformansDefteri,
    satislari_cek,
    site_olculerini_birlestir,
)
from sosyal.plan import gunun_plani
from sosyal.yorumlar import firsatlari_oku

# Rapor edilen varyant boyutları. Adlar kimlik sözlüğünden geliyor
# (`kimlik.Kimlik.sozluk`), çünkü rapor da tablo da aynı adları kullanmalı.
RAPOR_BOYUTLARI = (
    ("format", "Format"),
    ("hook_category", "Kanca türü"),
    ("cta_variant", "Çağrı"),
    ("caption_variant", "Açıklama"),
    ("destination", "Hedef"),
    ("length_bucket", "Uzunluk"),
    ("intent", "Amaç"),
    ("visual_variant", "Kapak görseli"),
)


def _dogrula(ayarlar) -> int:
    print(f"Site           : {ayarlar.site}")
    print(f"Supabase       : {'hazır' if ayarlar.depo_hazir else 'YOK'}")
    print(f"Instagram      : {'hazır' if ayarlar.instagram_hazir else 'YOK'}")
    if not ayarlar.instagram_hazir:
        return 0

    # Kontrol komutu da yeniliyor: sistemi uzun süre çalıştırmayan biri için
    # bu, jetonun ölmesini engelleyen ikinci fırsat.
    ayarlar = jetonu_tazele(ayarlar)
    try:
        hesap = hesabi_dogrula(ayarlar)
        print(
            f"Hesap          : @{hesap.get('username')} "
            f"({hesap.get('followers_count', '?')} takipçi, "
            f"{hesap.get('media_count', '?')} gönderi)"
        )
        print(f"Jeton          : {ayarlar.instagram_jeton_tarihi or 'tarih yok'} tarihli")

        # Kimliği okuyabilmek paylaşabilmek demek değil: ikisi ayrı izin.
        # Farkın ilk paylaşım denemesinde ortaya çıkması, video üretilip
        # yüklendikten sonra öğrenmek demek olurdu.
        izin, ayrinti = yayin_izni_var_mi(ayarlar)
        if izin:
            print(f"Yayın izni     : var — {ayrinti}")
        else:
            print(f"Yayın izni     : YOK — {ayrinti}")
            print(
                "                 Meta panelinde Permissions and features →\n"
                "                 instagram_business_content_publish eklenmeli,\n"
                "                 sonra jeton yeniden üretilmeli."
            )
            return 1
    except InstagramHatasi as hata:
        print(f"Hesap          : DOĞRULANAMADI — {hata}")
        return 1

    # Ölçüm izni ayrı ve yayın için gerekli değil: yoksa sistem yayımlamaya
    # devam ediyor, yalnızca öğrenmiyor. Bu yüzden uyarı, hata değil.
    hafiza = Hafiza(HAFIZA_YOLU)
    olculen = [k for k in hafiza.kayitlar if k.get("gonderi_id")]
    if olculen:
        ozet, _ = olculeri_guncelle(ayarlar)
        if ozet.get("izin_yok"):
            print("Ölçüm izni     : YOK — instagram_business_manage_insights")
            print("                 jeton.py yeniden çalıştırılıp izin verilmeli.")
        else:
            print(f"Ölçüm          : {ozet['olculen']} video ölçüldü")
    return 0


def _plani_yaz(ayarlar, gun: str | None, yenile: bool) -> int:
    veri = gunun_verisi(ayarlar, gun)
    hafiza = Hafiza(HAFIZA_YOLU)
    defter = PerformansDefteri(PERFORMANS_YOLU)
    plan = gunun_plani(
        REELS, veri["date"], veri, hafiza, defter,
        yenile=yenile, firsatlar=firsatlari_oku(FIRSAT_YOLU),
    )
    print(f"\n{veri['date']} planı")
    # Hedefi de yazdır: "hangi video uygulamaya, hangisi siteye" sorusunun
    # cevabı üretimden önce görülebilsin. Mağaza adresi tanımlı değilse
    # hepsi siteye gidiyor ve satırda sebebi yazıyor.
    veri["uygulama"] = ayarlar.uygulama
    gun_no = gun_sayisi(veri["date"])
    for satir in plan:
        veri["uygulamaya"] = uygulamaya_mi(satir.amac, gun_no)
        hedef = hedef_sec(satir.format, veri)
        if not ayarlar.uygulama:
            nereye = "site (ASTROVA_UYGULAMA tanımlı değil)"
        elif hedef.anahtar.startswith("uygulama"):
            nereye = "UYGULAMA"
        else:
            nereye = "site"
        print(
            f"\n  {satir.slot}. slot · {satir.format} · amaç={satir.amac} "
            f"({satir.obek}) · {satir.uzunluk} · kanca={satir.kanca_kategori or '-'}"
            f"\n      → {nereye}: {hedef.yazili}"
        )
        for sebep in satir.sebepler:
            print(f"      {sebep}")
        if satir.yedekler:
            print(f"      yedek: {', '.join(satir.yedekler)}")
    return 0 if plan else 1


def _raporu_yaz(defter: PerformansDefteri) -> int:
    if not defter.kayitlar:
        print("Henüz ölçülmüş video yok. `calistir.py --performans` ile toplanıyor.")
        return 0

    olculu = [k for k in defter.kayitlar.values() if k.get("olculer")]
    siteli = [k for k in defter.kayitlar.values() if k.get("site")]
    print(f"\n{len(olculu)} video ölçüldü, {len(siteli)} tanesinde site verisi var.")
    if not siteli:
        print(
            "Site verisi yok: karşılaştırma yalnızca platform tarafında yapılıyor.\n"
            "İki kaynak var, ikisi de aynı dosyaya yazıyor:\n"
            "  --site-olculeri indirilen.csv   GA4'ten oturum ve hesaplama\n"
            "  --satislar                      siteden satış — GA4 bunu göremiyor,\n"
            "                                  ödeme Shopier'in alan adında bitiyor"
        )

    for boyut, baslik in RAPOR_BOYUTLARI:
        satirlar = defter.ozet(boyut)
        if not satirlar:
            continue
        print(f"\n{baslik}")
        for satir in satirlar[:6]:
            isaret = " " if satir["yeterli"] else "·"
            is_puani = "-" if satir["is"] is None else satir["is"]
            print(
                f"  {isaret} {satir['deger']:<24} {satir['ornek']:>3} örnek "
                f"· platform {satir['platform']:<8} · iş {is_puani}"
            )
    print("\n(· işareti: örnek sayısı henüz karar vermeye yetmiyor)")
    return 0


def main() -> int:
    ayrıstırıcı = argparse.ArgumentParser(description="Astrova Instagram üretimi")
    ayrıstırıcı.add_argument("--gun", help="YYYY-AA-GG; verilmezse bugün")
    ayrıstırıcı.add_argument(
        "--format", choices=sorted(URETICILER), help="Planı ezip belirli bir format üret"
    )
    ayrıstırıcı.add_argument("--yayinlama", action="store_true", help="Yalnızca üret, paylaşma")
    ayrıstırıcı.add_argument("--dogrula", action="store_true", help="Kurulumu kontrol et")
    ayrıstırıcı.add_argument(
        "--hepsi", action="store_true", help="Günün üç Reels'ini birden üret"
    )
    ayrıstırıcı.add_argument(
        "--kaydir",
        type=int,
        default=0,
        help="Günün kaçıncı slotu (0, 1, 3 — günlük görevlerin kullandığı biçim)",
    )
    ayrıstırıcı.add_argument(
        "--telafi",
        type=int,
        metavar="SLOT",
        help=(
            "Bugünün planında SLOT'a kadar (dâhil) hâlâ paylaşılmamış her şeyi "
            "üretip paylaşır; zaten paylaşılmış slotlara dokunmaz. Günün kendi "
            "zamanı geçtiği için üretilememiş bir sabah slotunu öğleden sonra "
            "ya da akşam yakalamak için (bkz. kur.bat)."
        ),
    )
    ayrıstırıcı.add_argument("--plan", action="store_true", help="Günün planını göster")
    ayrıstırıcı.add_argument(
        "--yeniden-planla", action="store_true", help="Planı baştan hesapla"
    )
    ayrıstırıcı.add_argument(
        "--performans", action="store_true", help="Yayımlananların ölçülerini topla"
    )
    ayrıstırıcı.add_argument(
        "--yorumlar", action="store_true", help="Yorumlardan konu fırsatı çıkar"
    )
    ayrıstırıcı.add_argument(
        "--rapor", action="store_true", help="Şimdiye kadar öğrenilenler"
    )
    ayrıstırıcı.add_argument(
        "--satislar",
        action="store_true",
        help="Siteden içerik kimliği başına satış sayısını çek",
    )
    ayrıstırıcı.add_argument(
        "--site-olculeri",
        metavar="DOSYA",
        help="GA4'ten indirilen CSV (ya da hazır JSON) — iş ölçülerini deftere al",
    )
    secenekler = ayrıstırıcı.parse_args()

    ayarlar = ayarlari_oku()

    if secenekler.dogrula:
        return _dogrula(ayarlar)

    if secenekler.plan or secenekler.yeniden_planla:
        return _plani_yaz(ayarlar, secenekler.gun, secenekler.yeniden_planla)

    if secenekler.yorumlar:
        ozet = firsatlari_guncelle(ayarlar)
        if ozet.get("izin_yok"):
            print("Yorum izni yok (instagram_business_manage_comments).")
            print("jeton.py yeniden çalıştırılıp izin verilmeli.")
            return 1
        print(f"{ozet.get('yorum', 0)} yorum okundu.")
        for tema, sayi in (ozet.get("temalar") or {}).items():
            print(f"  {tema:<10} {sayi}")
        for ikili, sayi in (ozet.get("ikililer") or {}).items():
            print(f"  ikili {ikili:<20} {sayi}")
        return 0

    if secenekler.satislar:
        # GA4 dışa aktarımının kapatamadığı tek boşluk. Oturum ve hesaplama
        # sayısı oradan geliyor; satış gelemiyor, çünkü ödeme Shopier'in alan
        # adında yapılıyor ve dönüş GA4 için yeni bir oturum. `is_skoru`nun en
        # ağır terimi bu yüzden hep boştu.
        try:
            adet, toplam = satislari_cek(
                ayarlar.site, ayarlar.site_gizli_anahtar, SITE_OLCULERI_YOLU
            )
        except Exception as hata:  # ağ, yetki ya da migration eksikliği
            print(f"Satış ölçüsü alınamadı: {hata}", file=sys.stderr)
            return 1
        if not adet:
            print(
                "Atıflı sipariş yok.\n"
                "Videolardan gelen bağlantılar `utm_content` taşıyor mu ve\n"
                "20260901_siparis_atif.sql migration'ı çalıştı mı?"
            )
            return 0
        print(f"{adet} videoya satış verisi yazıldı ({toplam} satış).")
        defter = PerformansDefteri(PERFORMANS_YOLU)
        defter.site_olculerini_al(SITE_OLCULERI_YOLU)
        return _raporu_yaz(defter)

    if secenekler.site_olculeri:
        kaynak = Path(secenekler.site_olculeri)
        if not kaynak.exists():
            print(f"Dosya bulunamadı: {kaynak}", file=sys.stderr)
            return 1
        adet, taninanlar = site_olculerini_birlestir(kaynak, SITE_OLCULERI_YOLU)
        if not adet:
            print(
                "Dosyada içerik kimliği bulunamadı.\n"
                "GA4 raporunda 'Manuel reklam içeriği' (utm_content) boyutu\n"
                "sütun olarak bulunmalı; değerler ig_YYYYAAGG_sNN biçiminde."
            )
            return 1
        print(f"{adet} videonun site ölçüsü alındı → {SITE_OLCULERI_YOLU}")
        if taninanlar:
            print(f"Tanınan sütunlar: {', '.join(taninanlar)}")
        else:
            print(
                "Uyarı: oturum/hesaplama/satış sütunlarından hiçbiri tanınmadı;\n"
                "sayılar saklandı ama iş skoru hesaplanamıyor."
            )
        defter = PerformansDefteri(PERFORMANS_YOLU)
        defter.site_olculerini_al(SITE_OLCULERI_YOLU)
        return _raporu_yaz(defter)

    if secenekler.performans or secenekler.rapor:
        if secenekler.performans:
            ozet, defter = olculeri_guncelle(ayarlar)
            if ozet.get("izin_yok"):
                print("Ölçüm izni yok (instagram_business_manage_insights).")
                print(f"Sebep: {ozet.get('sebep', '-')}")
                print("jeton.py yeniden çalıştırılıp izin verilmeli.")
            else:
                print(
                    f"{ozet['olculen']} video ölçüldü, {ozet['atlanan']} atlandı, "
                    f"{ozet['hata']} hata."
                )
                if ozet.get("site_kaydi"):
                    print(f"{ozet['site_kaydi']} videoya site verisi eklendi.")
        else:
            defter = PerformansDefteri(PERFORMANS_YOLU)
            defter.site_olculerini_al(SITE_OLCULERI_YOLU)
        return _raporu_yaz(defter)

    if secenekler.hepsi or secenekler.telafi is not None:
        # Günün ilk işi ölçüm: plan dünkü videolardan öğrendikleriyle
        # kuruluyor ve ölçüm plandan sonra gelirse bir gün geç öğreniliyor.
        if ayarlar.instagram_hazir:
            ozet, _ = olculeri_guncelle(ayarlar)
            if ozet.get("olculen"):
                print(f"· {ozet['olculen']} videonun ölçüsü güncellendi.")

        sonuclar = gunun_uclusu(
            gun=secenekler.gun,
            yayinla=not secenekler.yayinlama,
            ayarlar=ayarlar,
            son_slot=secenekler.telafi,
        )
        print()
        basarili = 0
        for sonuc in sonuclar:
            durum = "yayınlandı" if sonuc.get("yayinlandi") else (
                sonuc.get("hata") or sonuc.get("not") or "üretildi"
            )
            print(
                f"Reel {sonuc.get('slot', '?')} · {sonuc.get('format', '?')} "
                f"· {sonuc.get('amac', '?')} — {durum}"
            )
            if not sonuc.get("hata"):
                basarili += 1
        # Üçünden en az biri çıktıysa gün başarılı sayılıyor: kalanın sebebi
        # klasöründeki log.jsonl dosyasında yazılı.
        return 0 if basarili else 1

    # Günlük görevlerin asıl çalıştığı yol burası: 10:00, 15:30 ve 21:00
    # görevlerinin üçü de buraya düşüyor ve hiçbiri `--hepsi` geçmiyor (bkz.
    # kur.bat). Ölçüm güncellemesi önceden yalnızca `--hepsi`/`--performans`
    # dalında vardı; gerçek günlük görevler onu hiç çağırmadığı için
    # `reels/performans.json` üretimden kopuk kaldı ve `deney.sec` günlerce
    # "hiç denenmemiş" diye keşif moduna düştü — ölçülmüş kazananlar
    # hiç görülmedi. Artık her slot kendi ölçümünü de güncelliyor.
    if ayarlar.instagram_hazir:
        ozet, _ = olculeri_guncelle(ayarlar)
        if ozet.get("olculen"):
            print(f"· {ozet['olculen']} videonun ölçüsü güncellendi.")

    try:
        sonuc = uret(
            gun=secenekler.gun,
            format_zorla=secenekler.format,
            yayinla=not secenekler.yayinlama,
            ayarlar=ayarlar,
            kaydir=secenekler.kaydir,
        )
    except Exception as hata:  # noqa: BLE001 — tek giriş noktası, hata görünür olmalı
        print(f"HATA: {hata}", file=sys.stderr)
        return 1

    print()
    print(f"Video   : {sonuc.get('video', '-')}")
    print(f"Süre    : {sonuc.get('sure_sn', 0)} sn")
    print(f"Kimlik  : {sonuc.get('icerik_id', '-')}")
    print(f"Hedef   : {sonuc.get('hedef', '-')}")
    print(f"Ölçümlü : {sonuc.get('olculu_adres', '-')}")
    print(f"Yayın   : {'evet' if sonuc.get('yayinlandi') else 'hayır'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
