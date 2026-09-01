"""Instagram API with Instagram Login ile yayın.

Facebook Sayfası yolu bırakıldı. Sebebi pratik: o yol hesabın Professional
olmasını, bir Facebook Sayfası'na bağlanmasını ve uygulamanın Sayfa izinlerini
(`pages_show_list`, `business_management`) talep edebilmesini istiyordu.
Sonuncusu uygulamanın kullanım örneğine bağlı ve panelde bulunamadığında hata
"izin yok" değil, boş bir sayfa listesi oluyordu — yani en çok zaman yakan
türden bir arıza.

Instagram Login yolunda Sayfa hiç yok: yetkilendirme doğrudan Instagram
hesabıyla yapılıyor, yayın da doğrudan o hesaba gidiyor.

Bedeli tek: jeton 60 günlük ve yenilenmesi gerekiyor. Sayfa jetonunun süresiz
olması bu yolun tek üstünlüğüydü. Sistem zaten her gün çalıştığı için yenileme
`jetonu_tazele` ile otomatiğe bağlandı — yani pratikte fark, kodun içinde
kalıyor.

Reels yayını yine iki adımlı ve arada beklemek zorunlu:

  1. `POST /{ig-user-id}/media` — "container" oluşturur ve videonun indirilip
     işlenmesini başlatır. Anında döner, ama video henüz hazır değil.
  2. Container `FINISHED` olana kadar beklenir. Bu adım atlanırsa yayın çağrısı
     "Media ID is not available" diye reddediliyor ve sebebi hiçbir yerde
     yazmıyor.
  3. `POST /{ig-user-id}/media_publish` — yayına alır.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from datetime import date, timedelta

from .ayar import Ayarlar, env_yaz

SURUM = "v23.0"
TABAN = f"https://graph.instagram.com/{SURUM}"
# Jeton uçları sürümsüz kökte duruyor; sürümlü yolda 400 dönüyorlar.
JETON_TABAN = "https://graph.instagram.com"
YETKI_TABAN = "https://www.instagram.com/oauth/authorize"
KOD_TABAN = "https://api.instagram.com/oauth/access_token"

# Instagram Login izinleri. Sayfa izinleriyle (`pages_*`) hiçbir ilgisi yok ve
# uygulama panelinde Instagram ürününün altında duruyorlar.
#
# Son ikisi yayın için gerekli değil, **öğrenme** için gerekli:
#
#   · `instagram_business_manage_insights` — yayımlanan bir Reel'in izlenme,
#     erişim, kaydetme, paylaşma ve ortalama izlenme süresi ölçüleri
#     (`GET /{media-id}/insights`). Bunlar olmadan hangi kancanın işe yaradığı
#     bilinemiyor ve sistem her gün aynı körlükle üretiyor.
#   · `instagram_business_manage_comments` — kendi gönderilerimizin yorumlarını
#     **okumak** (`GET /{media-id}/comments`). Yorumdan gelen tekrar eden soru,
#     bir sonraki videonun konusu oluyor.
#
# Eski bir jeton bu iki izni taşımıyor: kurulum sırasında istenmemişlerdi.
# Sistem bu durumda çalışmayı sürdürüyor, yalnızca öğrenme kapalı kalıyor
# (`performans.py` ve `yorumlar.py` izin hatasını sessizce yutuyor). Açmak
# için `jeton.py` yeniden çalıştırılıp izin ekranından geçilmesi yetiyor.
IZINLER = (
    "instagram_business_basic",
    "instagram_business_content_publish",
    "instagram_business_manage_insights",
    "instagram_business_manage_comments",
)


class InstagramHatasi(RuntimeError):
    pass


def _hata_metni(hata: urllib.error.HTTPError) -> str:
    govde = hata.read().decode("utf-8", "replace")
    try:
        cozum = json.loads(govde)
        # İki ayrı hata biçimi var: Graph'ın {"error": {...}} kabuğu ve jeton
        # uçlarının düz {"error_message": ...} gövdesi.
        if isinstance(cozum.get("error"), dict):
            return str(cozum["error"].get("message", govde[:400]))
        if cozum.get("error_message"):
            return str(cozum["error_message"])
    except Exception:
        pass
    return govde[:400]


def _cagir(yol: str, alanlar: dict[str, str], yontem: str = "POST", taban: str = TABAN) -> dict:
    veri = urllib.parse.urlencode(alanlar).encode("utf-8")
    if yontem == "GET":
        istek = urllib.request.Request(f"{taban}/{yol}?{veri.decode()}", method="GET")
    else:
        istek = urllib.request.Request(f"{taban}/{yol}", data=veri, method="POST")

    try:
        with urllib.request.urlopen(istek, timeout=120) as cevap:
            return json.loads(cevap.read().decode("utf-8"))
    except urllib.error.HTTPError as hata:
        raise InstagramHatasi(f"Instagram API {hata.code}: {_hata_metni(hata)}") from hata


# ── Kurulum: yetkilendirme ve jeton ─────────────────────────


def yetki_adresi(uygulama_id: str, yonlendirme: str) -> str:
    """Tarayıcıda açılacak onay adresi."""
    alanlar = {
        "client_id": uygulama_id,
        "redirect_uri": yonlendirme,
        "scope": ",".join(IZINLER),
        "response_type": "code",
    }
    return f"{YETKI_TABAN}?{urllib.parse.urlencode(alanlar)}"


def koddan_jeton(kod: str, uygulama_id: str, uygulama_sifresi: str, yonlendirme: str) -> dict:
    """Onay sonrası dönen kodu kısa ömürlü jetona çevirir.

    `{"access_token": ..., "user_id": ...}` döner. Kod tek kullanımlık ve
    dakikalar içinde ölüyor; ikinci kez denendiğinde hata "kod geçersiz"
    demiyor, "authorization code has been used" diyor.
    """
    # Bu uç graph.instagram.com'da değil api.instagram.com'da ve yalnızca POST
    # kabul ediyor.
    veri = urllib.parse.urlencode(
        {
            "client_id": uygulama_id,
            "client_secret": uygulama_sifresi,
            "grant_type": "authorization_code",
            "redirect_uri": yonlendirme,
            # Instagram onay adresine bazen "#_" ekliyor; kalırsa kod geçersiz.
            "code": kod.split("#")[0],
        }
    ).encode("utf-8")

    istek = urllib.request.Request(KOD_TABAN, data=veri, method="POST")
    try:
        with urllib.request.urlopen(istek, timeout=60) as cevap:
            return json.loads(cevap.read().decode("utf-8"))
    except urllib.error.HTTPError as hata:
        raise InstagramHatasi(f"Instagram API {hata.code}: {_hata_metni(hata)}") from hata


def uzun_omurlu_jeton(kisa_jeton: str, uygulama_sifresi: str) -> dict:
    """Kısa ömürlü jetonu 60 günlüğe çevirir. Kurulumda bir kez."""
    return _cagir(
        "access_token",
        {
            "grant_type": "ig_exchange_token",
            "client_secret": uygulama_sifresi,
            "access_token": kisa_jeton,
        },
        yontem="GET",
        taban=JETON_TABAN,
    )


def jetonu_yenile(jeton: str) -> dict:
    """60 günlük jetonun süresini 60 gün daha uzatır.

    Uygulama sırrı istemiyor: yenileme yalnızca jetonun kendisiyle yapılıyor.
    Jetonun en az 24 saatlik ve süresi dolmamış olması gerekiyor — bu yüzden
    yenileme her gün değil, `jetonu_tazele` içindeki eşiğe göre çağrılıyor.
    """
    return _cagir(
        "refresh_access_token",
        {"grant_type": "ig_refresh_token", "access_token": jeton},
        yontem="GET",
        taban=JETON_TABAN,
    )


# Yenileme eşiği. Meta jetonun en az 24 saatlik olmasını istiyor, üst sınır
# 60 gün. Yedi gün ikisinin ortasında: her çalıştırmada boş yere API'ye
# gidilmiyor ve sistem sekiz hafta üst üste çalışmasa bile jeton ölmüyor.
TAZELEME_GUNU = 7


def jetonu_tazele(ayarlar: Ayarlar) -> Ayarlar:
    """Jeton eskiyse yeniler ve `.env`'e yazar.

    Instagram Login jetonu 60 gün yaşıyor. Sistem her gün çalıştığı için
    yenileme kurulumda değil burada: kurulumda yapılan bir yenileme altmış gün
    sonra hiçbir işe yaramıyor.

    Yenileme başarısız olursa iş durmuyor. Elde hâlâ geçerli olabilecek bir
    jeton var ve asıl hata yayın adımında zaten görünür olacak; buradan
    dönmek, ağ bir saniye takıldığı için günün gönderisini iptal etmek olurdu.
    """
    if not ayarlar.instagram_hazir:
        return ayarlar

    try:
        alindi = date.fromisoformat(ayarlar.instagram_jeton_tarihi)
    except ValueError:
        # Tarih yoksa ya da bozuksa yenilemek doğru olan: jetonun yaşı
        # bilinmiyor demektir ve bilinmeyen yaş, 60 günden büyük olabilir.
        alindi = date.min

    if date.today() - alindi < timedelta(days=TAZELEME_GUNU):
        return ayarlar

    try:
        yeni = jetonu_yenile(ayarlar.instagram_jeton)["access_token"]
    except (InstagramHatasi, KeyError) as hata:
        print(f"· Jeton yenilenemedi ({hata}) — eldeki jetonla devam ediliyor.")
        return ayarlar

    env_yaz({"IG_JETON": yeni, "IG_JETON_TARIHI": date.today().isoformat()})
    print("· Jeton yenilendi (60 gün daha).")
    return replace(ayarlar, instagram_jeton=yeni, instagram_jeton_tarihi=date.today().isoformat())


# ── Günlük kullanım ─────────────────────────────────────────


def kim_bu(jeton: str) -> dict:
    """Jetonun hangi hesaba ait olduğunu söyler. Kurulumda kimliği buradan alıyoruz."""
    return _cagir(
        "me",
        {"fields": "user_id,username,account_type", "access_token": jeton},
        yontem="GET",
    )


def hesabi_dogrula(ayarlar: Ayarlar) -> dict:
    """Jetonun çalıştığını ve hangi hesaba bağlı olduğunu söyler."""
    return _cagir(
        "me",
        {
            "fields": "user_id,username,account_type,followers_count,media_count",
            "access_token": ayarlar.instagram_jeton,
        },
        yontem="GET",
    )


def yayin_izni_var_mi(ayarlar: Ayarlar) -> tuple[bool, str]:
    """Jeton gerçekten paylaşım yapabiliyor mu — bir şey paylaşmadan.

    Meta panelinde iznin "eklenmiş" görünmesi ile jetonun o izni taşıması ayrı
    şeyler ve arasındaki fark ancak ilk paylaşım denemesinde ortaya çıkıyor —
    yani video üretildikten, seslendirildikten ve yüklendikten sonra.

    `content_publishing_limit` bu sorunun ucuz cevabı: yalnızca
    `instagram_business_content_publish` iznine sahip bir jetonla okunabiliyor,
    hiçbir şey yayımlamıyor ve günlük kotanın ne kadarının kullanıldığını da
    söylüyor.
    """
    try:
        cevap = _cagir(
            f"{ayarlar.instagram_kullanici_id}/content_publishing_limit",
            {"fields": "config,quota_usage", "access_token": ayarlar.instagram_jeton},
            yontem="GET",
        )
    except InstagramHatasi as hata:
        return False, str(hata)

    satirlar = cevap.get("data") or [{}]
    kullanim = satirlar[0].get("quota_usage", "?")
    kota = (satirlar[0].get("config") or {}).get("quota_total", "?")
    return True, f"bugün {kullanim}/{kota} paylaşım kullanılmış"


# ── Ölçüm ve yorumlar ───────────────────────────────────────

# Reels için geçerli ölçüler (Instagram Platform, IG Media Insights).
# `impressions` 2 Temmuz 2024 sonrası üretilen medyada kaldırıldı; yerine
# `views` ve `reach` kullanılıyor.
REELS_OLCULERI = (
    "views",
    "reach",
    "likes",
    "comments",
    "saved",
    "shares",
    "total_interactions",
    "ig_reels_avg_watch_time",
)

# Ölçü listesi reddedilirse sırayla daralan yedekler. Meta bir ölçü tanımadığı
# anda isteğin tamamını reddediyor; hesap türüne ya da API sürümüne göre
# değişen tek bir ölçü yüzünden bütün ölçümü kaybetmemek için.
OLCU_YEDEKLERI = (
    ("views", "reach", "likes", "comments", "saved", "shares", "total_interactions"),
    ("reach", "likes", "comments", "saved", "shares"),
    ("reach",),
)


class OlcumYok(InstagramHatasi):
    """Ölçüm alınamadı — çoğunlukla jetonun izni yok demek.

    Ayrı bir tür olmasının sebebi çağıran tarafın ayırt edebilmesi: izin
    eksikliği beklenen bir durum ve günlük üretimi durdurmamalı; ağ hatası da
    öyle ama ikisi farklı şeyler söylüyor.
    """


def medya_olculeri(medya_id: str, ayarlar: Ayarlar) -> dict[str, float]:
    """Bir Reel'in ölçüleri. İzin yoksa `OlcumYok` fırlatır.

    Dönen sözlük `{"views": 1234, "reach": 900, ...}` biçiminde düz.
    """
    if not ayarlar.instagram_hazir:
        raise OlcumYok("IG_KULLANICI_ID ve IG_JETON girilmemiş.")

    son_hata = ""
    for olculer in (REELS_OLCULERI,) + OLCU_YEDEKLERI:
        try:
            cevap = _cagir(
                f"{medya_id}/insights",
                {"metric": ",".join(olculer), "access_token": ayarlar.instagram_jeton},
                yontem="GET",
            )
        except InstagramHatasi as hata:
            son_hata = str(hata)
            continue

        cikti: dict[str, float] = {}
        for satir in cevap.get("data", []):
            ad = satir.get("name")
            degerler = satir.get("values") or [{}]
            deger = degerler[0].get("value")
            if ad is not None and isinstance(deger, (int, float)):
                cikti[ad] = float(deger)
        if cikti:
            return cikti
        son_hata = "ölçü listesi boş döndü"

    raise OlcumYok(son_hata or "ölçüm alınamadı")


def yorumlari_al(medya_id: str, ayarlar: Ayarlar, en_fazla: int = 50) -> list[dict]:
    """Kendi gönderimizin yorumları. İzin yoksa `OlcumYok` fırlatır.

    Yalnızca okuma yapılıyor: yorum yazmak, silmek ya da gizlemek bu sistemin
    işi değil. Dönen alanlar `id`, `text`, `timestamp` — kullanıcı adı bile
    istenmiyor, çünkü konu fikri çıkarmak için gereken tek şey metin.
    """
    if not ayarlar.instagram_hazir:
        raise OlcumYok("IG_KULLANICI_ID ve IG_JETON girilmemiş.")
    try:
        cevap = _cagir(
            f"{medya_id}/comments",
            {
                "fields": "id,text,timestamp",
                "limit": str(max(1, min(en_fazla, 100))),
                "access_token": ayarlar.instagram_jeton,
            },
            yontem="GET",
        )
    except InstagramHatasi as hata:
        raise OlcumYok(str(hata)) from hata
    return list(cevap.get("data", []))


def reels_yayinla(
    video_url: str,
    aciklama: str,
    ayarlar: Ayarlar,
    kapak_url: str | None = None,
    bekleme_saniye: int = 300,
) -> str:
    """Videoyu Reels olarak yayına alır ve gönderi kimliğini döner."""
    if not ayarlar.instagram_hazir:
        raise InstagramHatasi("IG_KULLANICI_ID ve IG_JETON girilmemiş.")

    alanlar = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": aciklama,
        "share_to_feed": "true",
        "access_token": ayarlar.instagram_jeton,
    }
    if kapak_url:
        alanlar["cover_url"] = kapak_url

    konteyner = _cagir(f"{ayarlar.instagram_kullanici_id}/media", alanlar)["id"]

    # Meta videoyu kendi tarafına indirip işliyor; süresi dosya boyutuna ve o
    # anki yüke bağlı. Beklemeden yayınlamaya çalışmak en sık yapılan hata.
    basladi = time.time()
    while time.time() - basladi < bekleme_saniye:
        durum = _cagir(
            konteyner,
            {"fields": "status_code,status", "access_token": ayarlar.instagram_jeton},
            yontem="GET",
        )
        kod = durum.get("status_code")
        if kod == "FINISHED":
            break
        if kod == "ERROR":
            raise InstagramHatasi(f"Instagram videoyu işleyemedi: {durum.get('status')}")
        time.sleep(6)
    else:
        raise InstagramHatasi("Video işlenmesi zaman aşımına uğradı.")

    sonuc = _cagir(
        f"{ayarlar.instagram_kullanici_id}/media_publish",
        {"creation_id": konteyner, "access_token": ayarlar.instagram_jeton},
    )
    return str(sonuc["id"])
