"""Sistemin tek giriş noktası.

    python calistir.py                 bugünün sıradaki gönderisini üret ve yayınla
    python calistir.py --hepsi         günün üç Reels'ini birden üret
    python calistir.py --yayinlama     üret, yayınlama (klasöre yaz)
    python calistir.py --format yukselen
    python calistir.py --gun 2026-09-01
    python calistir.py --dogrula       anahtarlar çalışıyor mu, hesap hangisi

Günlük görevler üç ayrı saatte `--kaydir` ile çalışıyor (bkz. kur.bat);
`--hepsi` elle üretmek ya da bir günü baştan almak için.
"""
from __future__ import annotations

import argparse
import sys

# Windows konsolu varsayılan olarak cp1254 kullanıyor ve Türkçe çıktı
# okunamaz hâle geliyor. Kodlama burada zorlanıyor ki hata mesajları da
# okunabilsin — bir sistemin en çok okunan çıktısı hata mesajıdır.
for akis in (sys.stdout, sys.stderr):
    try:
        akis.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from sosyal.ayar import ayarlari_oku
from sosyal.gunluk import gunun_uclusu, uret
from sosyal.icerik import URETICILER
from sosyal.instagram import (
    InstagramHatasi,
    hesabi_dogrula,
    jetonu_tazele,
    yayin_izni_var_mi,
)


def main() -> int:
    ayrıstırıcı = argparse.ArgumentParser(description="Astrova Instagram üretimi")
    ayrıstırıcı.add_argument("--gun", help="YYYY-AA-GG; verilmezse bugün")
    ayrıstırıcı.add_argument(
        "--format", choices=sorted(URETICILER), help="Günün sırasını ezip belirli bir format üret"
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
        help="Günün formatını sırada bu kadar ileri kaydır (günün ikinci paylaşımı için)",
    )
    secenekler = ayrıstırıcı.parse_args()

    ayarlar = ayarlari_oku()

    if secenekler.dogrula:
        print(f"Site           : {ayarlar.site}")
        print(f"Supabase       : {'hazır' if ayarlar.depo_hazir else 'YOK'}")
        print(f"Instagram      : {'hazır' if ayarlar.instagram_hazir else 'YOK'}")
        if ayarlar.instagram_hazir:
            # Kontrol komutu da yeniliyor: sistemi uzun süre çalıştırmayan biri
            # için bu, jetonun ölmesini engelleyen ikinci fırsat.
            ayarlar = jetonu_tazele(ayarlar)
            try:
                hesap = hesabi_dogrula(ayarlar)
                print(
                    f"Hesap          : @{hesap.get('username')} "
                    f"({hesap.get('followers_count', '?')} takipçi, "
                    f"{hesap.get('media_count', '?')} gönderi)"
                )
                print(f"Jeton          : {ayarlar.instagram_jeton_tarihi or 'tarih yok'} tarihli")

                # Kimliği okuyabilmek paylaşabilmek demek değil: ikisi ayrı
                # izin. Farkın ilk paylaşım denemesinde ortaya çıkması, video
                # üretilip yüklendikten sonra öğrenmek demek olurdu.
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
        return 0

    if secenekler.hepsi:
        sonuclar = gunun_uclusu(
            gun=secenekler.gun,
            yayinla=not secenekler.yayinlama,
            ayarlar=ayarlar,
        )
        print()
        basarili = 0
        for sonuc in sonuclar:
            durum = "yayınlandı" if sonuc.get("yayinlandi") else (
                sonuc.get("hata") or sonuc.get("not") or "üretildi"
            )
            print(f"Reel {sonuc.get('slot', '?')} · {sonuc.get('format', '?')} — {durum}")
            if not sonuc.get("hata"):
                basarili += 1
        # Üçünden en az biri çıktıysa gün başarılı sayılıyor: kalanın sebebi
        # klasöründeki log.jsonl dosyasında yazılı.
        return 0 if basarili else 1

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
    print(f"Yayın   : {'evet' if sonuc.get('yayinlandi') else 'hayır'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
