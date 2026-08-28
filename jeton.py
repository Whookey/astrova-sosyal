"""Instagram bağlantısını kurar: kısa ömürlü bir jetondan kalıcı yapılandırma.

Meta'nın kurulumu bir insanın tarayıcıda yapması gereken tek iş, ama o işin
büyük kısmı da aslında mekanik: jetonu uzun ömürlüye çevirmek, hangi Facebook
Sayfası'na bağlı olduğunu bulmak, o sayfanın Instagram hesabının kimliğini
okumak ve doğru jetonu seçmek. Dördü de yanlış yapılmaya çok müsait ve yanlış
yapıldığında hata mesajı "izin yok" değil, boş bir liste oluyor.

Burada elle yapılan tek şey Graph API Explorer'dan bir jeton kopyalamak.
Gerisi bu betikte.

    python jeton.py --uygulama-id 123 --uygulama-sifresi abc --jeton EAAG...

Sonuç doğrudan `.env` dosyasına yazılır.

Neden Sayfa jetonu: uzun ömürlü bir KULLANICI jetonu 60 gün yaşıyor ve
altmışıncı gün sistem sessizce durur. Uzun ömürlü bir kullanıcı jetonuyla
alınan SAYFA jetonunun ise son kullanma tarihi yok. Aradaki fark, "iki ayda bir
elle yenilemek" ile "bir daha dokunmamak".
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sosyal.ayar import KOK  # noqa: E402
from sosyal.instagram import TABAN  # noqa: E402

for akis in (sys.stdout, sys.stderr):
    try:
        akis.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def _get(yol: str, alanlar: dict[str, str]) -> dict:
    adres = f"{TABAN}/{yol}?{urllib.parse.urlencode(alanlar)}"
    try:
        with urllib.request.urlopen(adres, timeout=60) as cevap:
            return json.loads(cevap.read().decode("utf-8"))
    except urllib.error.HTTPError as hata:
        govde = hata.read().decode("utf-8", "replace")
        try:
            mesaj = json.loads(govde)["error"]["message"]
        except Exception:
            mesaj = govde[:300]
        raise SystemExit(f"Graph API {hata.code}: {mesaj}") from hata


# Graph API Explorer'da seçilmesi gereken izinler. Biri eksik olduğunda Meta
# hata döndürmüyor, boş liste döndürüyor — eksiği söylemek bu betiğe kalıyor.
GEREKLI_IZINLER = (
    "instagram_basic",
    "instagram_content_publish",
    "pages_show_list",
    "pages_read_engagement",
    "business_management",
)


def _tani(uzun: str) -> None:
    """Sayfa bulunamadığında sebebini söyler.

    "Hiç sayfa yok", iki bambaşka durumun aynı çıktısı: jeton sayfayı
    göremiyor olabilir ya da hesabın gerçekten sayfası olmayabilir. İkisini
    ayırmadan verilen tavsiye, doğru kurulmuş bir hesapta insanı Instagram
    ayarlarında boşuna dolaştırıyor.
    """
    try:
        kim = _get("me", {"fields": "name", "access_token": uzun}).get("name", "?")
        izinler = _get("me/permissions", {"access_token": uzun}).get("data", [])
    except SystemExit:
        return

    verilen = {satir["permission"] for satir in izinler if satir.get("status") == "granted"}
    eksik = [izin for izin in GEREKLI_IZINLER if izin not in verilen]

    print(f"\nJeton şu hesaba ait: {kim}", file=sys.stderr)
    if eksik:
        print(
            "Jetonda eksik izinler: " + ", ".join(eksik) + "\n\n"
            "Sebep bu. İzni listeye eklemek yetmiyor — jetonun o izinle\n"
            "yeniden üretilmesi gerekiyor:\n"
            "  1. Graph API Explorer'da izinleri ekle\n"
            "  2. Tekrar 'Erişim anahtarı oluştur'a bas\n"
            "  3. Açılan Facebook penceresinde SAYFAYI SEÇ — varsayılan olarak\n"
            "     seçili gelmiyor — ve onayla\n"
            "  4. Çıkan yeni jetonla bu komutu tekrar çalıştır",
            file=sys.stderr,
        )
    else:
        print(
            "İzinler tam ama hiçbir Sayfa görünmüyor. Jeton üretilirken açılan\n"
            "onay penceresinde sayfa işaretlenmemiş olabilir: Graph API\n"
            "Explorer'da jetonu yeniden üret ve o pencerede sayfayı seç.\n"
            "Sayfa gerçekten yoksa Instagram uygulamasında Ayarlar → Hesap türü\n"
            "ve araçlar → Profesyonel hesaba geç adımından oluşturulabiliyor.",
            file=sys.stderr,
        )


def _env_guncelle(degerler: dict[str, str]) -> Path:
    yol = KOK / ".env"
    satirlar = yol.read_text(encoding="utf-8").splitlines() if yol.exists() else []
    yazildi = set()

    for i, satir in enumerate(satirlar):
        for anahtar, deger in degerler.items():
            if satir.startswith(f"{anahtar}="):
                satirlar[i] = f"{anahtar}={deger}"
                yazildi.add(anahtar)

    for anahtar, deger in degerler.items():
        if anahtar not in yazildi:
            satirlar.append(f"{anahtar}={deger}")

    yol.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    return yol


def main() -> int:
    ayrıstırıcı = argparse.ArgumentParser(description="Instagram bağlantısını kur")
    ayrıstırıcı.add_argument("--uygulama-id", required=True, help="Meta uygulama numarası")
    ayrıstırıcı.add_argument("--uygulama-sifresi", required=True, help="Meta uygulama sırrı")
    ayrıstırıcı.add_argument(
        "--jeton", required=True, help="Graph API Explorer'dan kopyalanan kısa ömürlü jeton"
    )
    secenekler = ayrıstırıcı.parse_args()

    print("1/4  Jeton uzun ömürlüye çevriliyor…")
    uzun = _get(
        "oauth/access_token",
        {
            "grant_type": "fb_exchange_token",
            "client_id": secenekler.uygulama_id,
            "client_secret": secenekler.uygulama_sifresi,
            "fb_exchange_token": secenekler.jeton,
        },
    )["access_token"]

    print("2/4  Facebook Sayfaları aranıyor…")
    sayfalar = _get("me/accounts", {"access_token": uzun}).get("data", [])
    if not sayfalar:
        print("\nHiç Facebook Sayfası bulunamadı.", file=sys.stderr)
        _tani(uzun)
        return 1

    print("3/4  Sayfaların Instagram hesapları okunuyor…")
    bulunan: list[tuple[dict, dict]] = []
    for sayfa in sayfalar:
        detay = _get(
            sayfa["id"],
            {
                "fields": "instagram_business_account{id,username,followers_count}",
                # Sayfa jetonuyla soruluyor: kullanıcı jetonu bazı sayfalarda
                # bu alanı boş döndürüyor ve sebep hiçbir yerde yazmıyor.
                "access_token": sayfa["access_token"],
            },
        )
        hesap = detay.get("instagram_business_account")
        if hesap:
            bulunan.append((sayfa, hesap))

    if not bulunan:
        print(
            "\nSayfa var ama bağlı bir Instagram İşletme hesabı yok.\n"
            "Facebook Sayfası → Ayarlar → Bağlı hesaplar → Instagram\n"
            "adımından bağladıktan sonra bu komutu tekrar çalıştır.",
            file=sys.stderr,
        )
        return 1

    if len(bulunan) > 1:
        print("\nBirden fazla hesap bulundu:")
        for sira, (sayfa, hesap) in enumerate(bulunan, 1):
            print(f"  {sira}. @{hesap.get('username')} — {sayfa.get('name')}")
        secim = input("Hangisi? (numara): ").strip()
        try:
            sayfa, hesap = bulunan[int(secim) - 1]
        except (ValueError, IndexError):
            print("Geçersiz seçim.", file=sys.stderr)
            return 1
    else:
        sayfa, hesap = bulunan[0]

    print("4/4  .env dosyasına yazılıyor…")
    # Sayfa jetonunun son kullanma tarihi yok; kullanıcı jetonu 60 günde ölür.
    yol = _env_guncelle(
        {"IG_KULLANICI_ID": hesap["id"], "IG_JETON": sayfa["access_token"]}
    )

    print()
    print(f"Bağlandı: @{hesap.get('username')} ({hesap.get('followers_count', '?')} takipçi)")
    print(f"Yazıldı : {yol}")
    print()
    print("Kontrol için:  calistir.bat --dogrula")
    print("İlk paylaşım:  calistir.bat")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
