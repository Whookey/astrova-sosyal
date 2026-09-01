"""Instagram bağlantısını kurar — Instagram Login yolu.

Facebook Sayfası yok. Yetkilendirme doğrudan Instagram hesabıyla yapılıyor,
yani Sayfa oluşturmak, bağlamak ve uygulamanın Sayfa izinlerini talep
edebilmesini sağlamak diye üç adım birden düşüyor.

Elle yapılan tek şey: açılan adresi tarayıcıda onaylamak ve dönen adresteki
`code=` değerini buraya yapıştırmak. Gerisi burada.

    python jeton.py --uygulama-id 123 --uygulama-sifresi abc

Kodu zaten elindeyse tek seferde de çalışır:

    python jeton.py --uygulama-id 123 --uygulama-sifresi abc --kod AQB...

`--uygulama-id` ve `--uygulama-sifresi`, Meta panelinde uygulamanın Instagram
ürününün altındaki **Instagram uygulama kimliği** ve **Instagram uygulama
gizli anahtarı** — Facebook uygulama kimliğiyle aynı değiller ve karıştırmak
"client_id geçersiz" hatası veriyor.

Sonuç doğrudan `.env` dosyasına yazılır.
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.parse
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sosyal.ayar import ayarlari_oku, env_yaz  # noqa: E402
from sosyal.instagram import (  # noqa: E402
    InstagramHatasi,
    kim_bu,
    koddan_jeton,
    uzun_omurlu_jeton,
    yetki_adresi,
)

for akis in (sys.stdout, sys.stderr):
    try:
        akis.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

# Onaydan sonra tarayıcının döneceği adres. Meta HTTPS şart koşuyor, yani
# localhost kullanılamıyor; sitenin kendisi zaten elimizde ve `?code=...`
# eklendiğinde normal şekilde açılıyor. Aynı adres Meta panelindeki
# "Yönlendirme URI'leri" listesine de yazılmak zorunda, harfi harfine.
VARSAYILAN_YONLENDIRME = "https://astro-va.com/"


def _sirri_dogrula(sir: str) -> None:
    """Uygulama sırrı mı, hesap parolası mı.

    İkisi de "şifre" diye anıldığı için karışması çok kolay ve karıştığında
    Meta'nın verdiği hata ("Invalid authorization code") yanlış yeri
    gösteriyor — insan kodu suçlayıp yenisini almaya çalışıyor. Uygulama sırrı
    her zaman 32 karakterlik onaltılık bir dizi; bunu kontrol etmek bir satır.
    """
    if re.fullmatch(r"[0-9a-fA-F]{32}", sir.strip()):
        return
    raise SystemExit(
        "--uygulama-sifresi bir Meta uygulama sırrı değil.\n\n"
        "Beklenen: 32 karakterlik onaltılık dizi (örn. 0a1b2c3d…).\n"
        f"Verilen : {len(sir.strip())} karakter.\n\n"
        "Bu, Instagram hesabının parolası DEĞİL. Meta panelinde\n"
        "Instagram → API setup with Instagram login sayfasında,\n"
        "Instagram app ID'nin yanındaki \"Instagram app secret\" alanında —\n"
        "\"Show\" düğmesiyle görünür oluyor."
    )


def _koddan_ayikla(girdi: str) -> str:
    """Yapıştırılan şey ham kod da olabilir, dönen adresin tamamı da.

    Kullanıcıdan "adres çubuğundaki uzun metinden yalnızca code= sonrasını
    kopyala" istemek gereksiz bir hata kaynağı; ikisini de kabul etmek bir
    satır.
    """
    girdi = girdi.strip()

    # Adres iki kez girilmis: "?code=https://astro-va.com/?code=AQ..." Bu,
    # ornekteki yer tutucunun uzerine adresin tamaminin yapistirilmasiyla
    # oluyor ve sonuc, kod diye gonderilen bir adres oluyor.
    if girdi.count("?code=") > 1:
        raise SystemExit(
            "Adres iki kez girilmiş görünüyor:\n"
            f"  {girdi[:90]}…\n\n"
            "--kod yalnızca telefondan kopyaladığın adresin kendisini alır,\n"
            "bir örneğin içine yerleştirilmiş hâlini değil:\n"
            '  --kod "https://astro-va.com/?code=AQ..."'
        )

    if girdi.startswith("http"):
        sorgu = urllib.parse.urlparse(girdi).query
        kodlar = urllib.parse.parse_qs(sorgu).get("code")
        if not kodlar:
            raise SystemExit("Adreste code= bulunamadı. Onay ekranını tamamladın mı?")
        girdi = kodlar[0]
    # Instagram onay adresine "#_" ekliyor; kalırsa kod geçersiz sayılıyor.
    return girdi.split("#")[0]


def _hazir_jetonla_baglan(jeton: str, uygulama_sifresi: str | None) -> int:
    """Meta panelinden alınmış bir jetonla kurulumu bitirir.

    Panel, hesabı bağlayınca jetonu doğrudan veriyor. O jeton elde varken
    tarayıcı onayından geçmek gereksiz bir adım — ve yönlendirme adresini
    panele yazma zorunluluğunu da ortadan kaldırıyor.

    Panelin verdiği jetonun ömrü belli değil; kısa ömürlüyse uzatılıyor,
    uzatılamıyorsa olduğu gibi kabul ediliyor. Yanlış tahmin etmektense
    denemek doğru: uzun ömürlü bir jetonu uzatmaya çalışmak yalnızca hata
    döndürüyor, kısa ömürlüsünü uzatmamak ise sistemi bir saat sonra
    durduruyor.
    """
    kimlik = kim_bu(jeton)
    print(f"Hesap : @{kimlik.get('username')} ({kimlik.get('account_type', '?')})")

    if uygulama_sifresi:
        try:
            uzun = uzun_omurlu_jeton(jeton, uygulama_sifresi)
            jeton = uzun["access_token"]
            print(f"Jeton : {int(uzun.get('expires_in', 0)) // 86400} gün geçerli")
        except InstagramHatasi as hata:
            print(f"Jeton : uzatılamadı ({hata}) — panelden gelen hâliyle kullanılıyor")
    else:
        print("Jeton : uygulama sırrı verilmedi, panelden gelen hâliyle kullanılıyor")

    yol = env_yaz(
        {
            "IG_KULLANICI_ID": str(kimlik["user_id"]),
            "IG_JETON": jeton,
            "IG_JETON_TARIHI": date.today().isoformat(),
        }
    )
    print(f"Yazıldı : {yol}")
    print()
    print("Kontrol için:  calistir.bat --dogrula")
    print("İlk paylaşım:  calistir.bat")
    return 0


def main() -> int:
    ayrıstırıcı = argparse.ArgumentParser(description="Instagram bağlantısını kur")
    ayrıstırıcı.add_argument("--uygulama-id", help="Instagram uygulama kimliği")
    ayrıstırıcı.add_argument("--uygulama-sifresi", help="Instagram uygulama gizli anahtarı")
    ayrıstırıcı.add_argument(
        "--yonlendirme",
        default=VARSAYILAN_YONLENDIRME,
        help=f"Meta panelindeki yönlendirme adresi (varsayılan: {VARSAYILAN_YONLENDIRME})",
    )
    ayrıstırıcı.add_argument("--kod", help="Onay sonrası dönen code değeri ya da adresin tamamı")
    ayrıstırıcı.add_argument(
        "--hazir-jeton",
        help="Meta panelindeki 'Generate access token' adımından alınan jeton. "
        "Verilirse tarayıcı onayına hiç gidilmez.",
    )
    secenekler = ayrıstırıcı.parse_args()

    # Bayrak verilmediyse `.env` okunuyor. Sebebi tekrar: izin listesi
    # değiştiğinde yetkilendirmenin baştan yapılması gerekiyor ve o an
    # kimliği ve sırrı yeniden bulmak, işin en yorucu kısmı oluyor. Bir kez
    # verildiyse bir daha sorulmuyor.
    _ayarlar = ayarlari_oku()
    secenekler.uygulama_id = secenekler.uygulama_id or _ayarlar.instagram_uygulama_id
    secenekler.uygulama_sifresi = (
        secenekler.uygulama_sifresi or _ayarlar.instagram_uygulama_sifresi
    )

    if secenekler.uygulama_sifresi:
        _sirri_dogrula(secenekler.uygulama_sifresi)

    if secenekler.hazir_jeton:
        try:
            return _hazir_jetonla_baglan(secenekler.hazir_jeton, secenekler.uygulama_sifresi)
        except (InstagramHatasi, KeyError) as hata:
            print(f"\nJeton çalışmıyor: {hata}", file=sys.stderr)
            return 1

    if not secenekler.uygulama_id or not secenekler.uygulama_sifresi:
        ayrıstırıcı.error(
            "--uygulama-id ve --uygulama-sifresi gerekli "
            "(ya da .env içinde IG_UYGULAMA_ID / IG_UYGULAMA_SIFRESI, "
            "ya da hazır bir jeton için --hazir-jeton)"
        )

    adres = yetki_adresi(secenekler.uygulama_id, secenekler.yonlendirme)

    kod = secenekler.kod
    if not kod:
        print("1/3  Onay bekleniyor.")
        print("\nBu adresi tarayıcıda aç ve izin ver:\n")
        print(adres)
        print(
            "\nOnayladıktan sonra tarayıcı şuraya döner:\n"
            f"  {secenekler.yonlendirme}?code=AQB...\n"
            "Adres çubuğundaki adresin tamamını kopyalayıp buraya yapıştır."
        )
        kod = input("\nAdres (ya da yalnızca kod): ")

        # Windows konsolu, satir icine yapistirilan metni 254 karakterde
        # kesiyor ve kestigini soylemiyor. Instagram'in kodu bu sinirin
        # hemen ustunde: adresle birlikte yapistirilan metnin kuyrugu
        # dusuyor ve Meta eksik koda "verification code gecersiz" diyor --
        # yani hata, adresin yanlis oldugunu ima eden bir mesaj oluyor.
        if 250 <= len(kod.strip()) <= 258:
            print(
                "\nYapıştırılan metin 254 karakterde kesilmiş görünüyor —\n"
                "Windows konsolunun sınırı bu ve kesildiğini söylemiyor.\n"
                "Kodu komut satırından ver, o sınıra takılmıyor:\n\n"
                '  venv\\Scripts\\python jeton.py --uygulama-id ... '
                '--uygulama-sifresi ... --kod "ADRESIN_TAMAMI"\n\n'
                "Tırnaklar önemli.",
                file=sys.stderr,
            )
            return 1

    kod = _koddan_ayikla(kod)

    # Yonlendirme adresinin iki bicimi de deneniyor: sondaki egik cizgi Meta
    # tarafinda kimi yerde korunuyor kimi yerde duruluyor ve fark tek basina
    # bu hatayi verdirmeye yetiyor. Basarisiz bir degisim kodu harcamiyor, o
    # yuzden ikinci deneme bedava; kod gercekten harcanmissa Meta'nin mesaji
    # da degisiyor ve dogru olani soyluyor.
    ilk = secenekler.yonlendirme
    ikinci = ilk.rstrip("/") if ilk.endswith("/") else ilk + "/"

    try:
        print("2/3  Kod jetona çevriliyor…")
        try:
            kisa = koddan_jeton(kod, secenekler.uygulama_id, secenekler.uygulama_sifresi, ilk)
        except InstagramHatasi as hata:
            if "verification code" not in str(hata) and "redirect_uri" not in str(hata):
                raise
            print(f"     {ilk} olmadı, {ikinci} deneniyor…")
            kisa = koddan_jeton(kod, secenekler.uygulama_id, secenekler.uygulama_sifresi, ikinci)

        print("3/3  Jeton uzun ömürlüye çevriliyor…")
        uzun = uzun_omurlu_jeton(kisa["access_token"], secenekler.uygulama_sifresi)
    except InstagramHatasi as hata:
        print(f"\n{hata}", file=sys.stderr)

        # Meta bu iki durumu tek mesajla anlatiyor: "verification code"
        # dogrulanamadi dedigi zaman ya adres farkli ya da kod olmus. Ikisini
        # ayirt edemedigimiz icin ikisi de yaziliyor -- yanlis olani tek
        # basina yazmak insani var olmayan bir sorunu aramaya yolluyor.
        if "verification code" in str(hata) or "redirect_uri" in str(hata):
            print(
                f"\nYönlendirme adresinin iki biçimi de denendi:\n"
                f"  {ilk}\n  {ikinci}\n"
                f"Kod uzunluğu: {len(kod)} karakter\n\n"
                "Geriye iki ihtimal kalıyor:\n\n"
                "1. Gizli anahtar yanlış. Meta'nın iki ayrı sırrı var ve bu uçta\n"
                "   yalnızca Instagram olanı çalışıyor:\n"
                "     · Instagram app secret — Instagram → API setup with\n"
                "       Instagram login sayfasında, app ID'nin yanında (\"Show\")\n"
                "     · Facebook app secret — App settings → Basic\n"
                "   İkincisini kullandıysan hata bu satırdır. Yetkilendirme\n"
                "   adımı geçtiği için uygulama kimliği doğru demektir; yanlış\n"
                "   olabilecek tek şey sır.\n\n"
                "2. Kod ölmüş ya da ikinci kez kullanılmış. Kod tek kullanımlık;\n"
                "   aynı kodla ikinci deneme her zaman başarısız. Adresi\n"
                "   telefonda yeniden aç, yeni kodu al.",
                file=sys.stderr,
            )
        elif "has been used" in str(hata) or "expired" in str(hata):
            print(
                "\nKod tek kullanımlık ve dakikalar içinde ölüyor. Adresi\n"
                "tarayıcıda yeniden açıp yeni bir kod al.",
                file=sys.stderr,
            )
        elif "Invalid platform" in str(hata):
            print(
                "\nUygulama kimliği ya da gizli anahtar yanlış. Bunların\n"
                "Instagram olanları gerekiyor (panelde Instagram app ID /\n"
                "Instagram app secret), Facebook uygulamasınınkiler değil.",
                file=sys.stderr,
            )
        return 1

    yol = env_yaz(
        {
            "IG_KULLANICI_ID": str(kisa["user_id"]),
            "IG_JETON": uzun["access_token"],
            # Kimlik ve sır da yazılıyor: bir sonraki yetkilendirme (yeni bir
            # izin eklendiğinde) bayraksız çalışsın.
            "IG_UYGULAMA_ID": secenekler.uygulama_id,
            "IG_UYGULAMA_SIFRESI": secenekler.uygulama_sifresi,
            # Yenileme kararı bu tarihe bakıyor; yazılmazsa sistem jetonun
            # yaşını bilemiyor ve her çalıştırmada yenilemeye kalkıyor.
            "IG_JETON_TARIHI": date.today().isoformat(),
        }
    )

    gun = int(uzun.get("expires_in", 0)) // 86400
    print()
    print(f"Bağlandı. Jeton {gun} gün geçerli, sistem süresi dolmadan yeniliyor.")
    print(f"Yazıldı : {yol}")
    print()
    print("Kontrol için:  calistir.bat --dogrula")
    print("İlk paylaşım:  calistir.bat")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
