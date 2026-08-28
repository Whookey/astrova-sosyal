"""Instagram Graph API ile yayın.

Meta'nın Reels yayını iki adımlı ve arada beklemek zorunlu:

  1. `POST /{ig-user-id}/media` — bir "container" oluşturur ve videonun
     indirilip işlenmesini başlatır. Anında döner, ama video henüz hazır değil.
  2. Container `FINISHED` olana kadar beklenir. Bu adım atlanırsa yayın
     çağrısı "Media ID is not available" diye reddediliyor ve neden olduğu
     hiçbir yerde yazmıyor.
  3. `POST /{ig-user-id}/media_publish` — yayına alır.

Hesabın Professional (İşletme/Yaratıcı) olması ve bir Facebook Sayfası'na bağlı
olması şart. Kişisel hesaplarda bu uçlar hiç açılmıyor — hata mesajı da
"yetkiniz yok" değil, boş bir izin listesi oluyor.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from .ayar import Ayarlar

SURUM = "v21.0"
TABAN = f"https://graph.facebook.com/{SURUM}"


class InstagramHatasi(RuntimeError):
    pass


def _cagir(yol: str, alanlar: dict[str, str], yontem: str = "POST") -> dict:
    veri = urllib.parse.urlencode(alanlar).encode("utf-8")
    if yontem == "GET":
        istek = urllib.request.Request(f"{TABAN}/{yol}?{veri.decode()}", method="GET")
    else:
        istek = urllib.request.Request(f"{TABAN}/{yol}", data=veri, method="POST")

    try:
        with urllib.request.urlopen(istek, timeout=120) as cevap:
            return json.loads(cevap.read().decode("utf-8"))
    except urllib.error.HTTPError as hata:
        govde = hata.read().decode("utf-8", "replace")
        try:
            ayrinti = json.loads(govde)["error"]["message"]
        except Exception:
            ayrinti = govde[:400]
        raise InstagramHatasi(f"Graph API {hata.code}: {ayrinti}") from hata


def hesabi_dogrula(ayarlar: Ayarlar) -> dict:
    """Jetonun çalıştığını ve hangi hesaba bağlı olduğunu söyler."""
    return _cagir(
        ayarlar.instagram_kullanici_id,
        {
            "fields": "id,username,name,followers_count,media_count",
            "access_token": ayarlar.instagram_jeton,
        },
        yontem="GET",
    )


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


def uzun_omurlu_jeton(kisa_jeton: str, uygulama_id: str, uygulama_sifresi: str) -> dict:
    """Meta panelinden alınan kısa ömürlü jetonu 60 günlüğe çevirir.

    Kısa jeton bir saatte ölüyor ve sistem ertesi gün çalışmıyor. Bu çağrı
    kurulumda bir kez yapılıyor; sonrasında `jetonu_tazele` süreyi uzatıyor.
    """
    return _cagir(
        "oauth/access_token",
        {
            "grant_type": "fb_exchange_token",
            "client_id": uygulama_id,
            "client_secret": uygulama_sifresi,
            "fb_exchange_token": kisa_jeton,
        },
        yontem="GET",
    )
