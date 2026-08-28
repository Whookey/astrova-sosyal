"""Videoyu Instagram'ın erişebileceği bir adrese koyar.

Instagram Graph API dosya yüklemesi kabul etmiyor: `video_url` alanına herkese
açık bir HTTPS adresi veriyorsun ve videoyu Meta'nın sunucuları kendisi
indiriyor. Yani üretilen dosyanın bir yerde yayımlanması şart.

Supabase seçildi çünkü zaten var — site orayı kullanıyor ve anahtar elimizde.
Yeni bir servis (S3, Cloudinary) eklemek yalnızca ikinci bir fatura ve ikinci
bir anahtar demek olurdu.

Yayımlandıktan sonra dosya silinebilir; Instagram videoyu kendi tarafına
kopyalamış oluyor. Silmek isteğe bağlı bırakıldı: bir paylaşım hata verdiğinde
elde dosyanın kalması işe yarıyor.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

from .ayar import Ayarlar


class DepoHatasi(RuntimeError):
    pass


def _istek(adres: str, yontem: str, ayarlar: Ayarlar, govde: bytes | None = None,
           icerik_turu: str | None = None) -> bytes:
    istek = urllib.request.Request(adres, data=govde, method=yontem)
    istek.add_header("Authorization", f"Bearer {ayarlar.supabase_anahtar}")
    istek.add_header("apikey", ayarlar.supabase_anahtar)
    if icerik_turu:
        istek.add_header("Content-Type", icerik_turu)
    try:
        with urllib.request.urlopen(istek, timeout=180) as cevap:
            return cevap.read()
    except urllib.error.HTTPError as hata:
        detay = hata.read().decode("utf-8", "replace")[:400]
        raise DepoHatasi(f"Supabase {yontem} {hata.code}: {detay}") from hata


def _kova_olustur(ayarlar: Ayarlar, boyut_siniri: int | None) -> None:
    alanlar: dict = {
        "name": ayarlar.supabase_kova,
        "id": ayarlar.supabase_kova,
        "public": True,
        "allowed_mime_types": ["video/mp4", "image/png", "image/jpeg"],
    }
    if boyut_siniri is not None:
        alanlar["file_size_limit"] = boyut_siniri

    _istek(
        f"{ayarlar.supabase_url}/storage/v1/bucket",
        "POST",
        ayarlar,
        json.dumps(alanlar).encode("utf-8"),
        "application/json",
    )


def kovayi_hazirla(ayarlar: Ayarlar) -> None:
    """Kovayı yoksa oluşturur. Herkese açık: Meta'nın indirebilmesi gerekiyor."""
    # Kova başına sınır, projenin kendi tavanını aşamıyor: ücretsiz planda o
    # tavan 50 MB ve daha büyüğünü isteyen çağrı "EntityTooLarge" ile
    # reddediliyor — kova hiç oluşmuyor. Otuz saniyelik dikey bir video 1-3 MB,
    # yani 50 MB fazlasıyla yetiyor. Yine de reddedilirse sınırsız deneniyor:
    # projenin kendi tavanı zaten sınır ve kovanın olmaması her şeyi durduruyor.
    for sinir in (50 * 1024 * 1024, None):
        try:
            _kova_olustur(ayarlar, sinir)
            return
        except DepoHatasi as hata:
            metin = str(hata)
            # Zaten varsa Supabase 400 "Duplicate" dönüyor; bu bir hata değil.
            if "Duplicate" in metin or "already exists" in metin:
                return
            if "EntityTooLarge" in metin or "exceeded the maximum" in metin:
                continue
            raise


def yukle(yol: Path, ad: str, ayarlar: Ayarlar) -> str:
    """Dosyayı yükler ve herkese açık adresini döner."""
    if not ayarlar.depo_hazir:
        raise DepoHatasi("Supabase yapılandırılmamış (SUPABASE_URL / SERVICE_ROLE_KEY).")

    kovayi_hazirla(ayarlar)

    tur = "video/mp4" if yol.suffix == ".mp4" else "image/png"
    adres = f"{ayarlar.supabase_url}/storage/v1/object/{ayarlar.supabase_kova}/{ad}"

    istek = urllib.request.Request(adres, data=yol.read_bytes(), method="POST")
    istek.add_header("Authorization", f"Bearer {ayarlar.supabase_anahtar}")
    istek.add_header("apikey", ayarlar.supabase_anahtar)
    istek.add_header("Content-Type", tur)
    # Aynı gün ikinci kez çalıştırıldığında yükleme çakışmasın.
    istek.add_header("x-upsert", "true")

    try:
        with urllib.request.urlopen(istek, timeout=300) as cevap:
            cevap.read()
    except urllib.error.HTTPError as hata:
        detay = hata.read().decode("utf-8", "replace")[:400]
        raise DepoHatasi(f"Yükleme başarısız ({hata.code}): {detay}") from hata

    return f"{ayarlar.supabase_url}/storage/v1/object/public/{ayarlar.supabase_kova}/{ad}"


def sil(ad: str, ayarlar: Ayarlar) -> None:
    """Yayımlandıktan sonra temizlik. Başarısızlığı sorun değil, log yeter."""
    try:
        _istek(
            f"{ayarlar.supabase_url}/storage/v1/object/{ayarlar.supabase_kova}/{ad}",
            "DELETE",
            ayarlar,
        )
    except DepoHatasi:
        pass
