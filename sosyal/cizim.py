"""Arka plan ile yazı katmanının ortak kullandığı küçük çizim işleri.

Ayrı bir dosyada olmalarının sebebi tek: ikisi de aynı yumuşatma eğrisini ve
aynı saydamlık yapıştırmasını kullanıyor, iki kopya tutulursa biri
değiştirildiğinde hareketin ritmi katmanlar arasında ayrışıyor.
"""
from __future__ import annotations

from PIL import Image

Renk = tuple[int, int, int]


def karistir(a: Renk, b: Renk, k: float) -> Renk:
    """İki rengi karıştırır (k=0 → a, k=1 → b).

    Neon tonlar zemine bu fonksiyonla oturuyor: saf neon bir çizgi ekranda
    yanıyor ve arkasındaki her şeyi bastırıyor, zeminle karıştırılmış hâli
    ise ışık gibi duruyor.
    """
    k = max(0.0, min(1.0, k))
    return (
        int(a[0] + (b[0] - a[0]) * k),
        int(a[1] + (b[1] - a[1]) * k),
        int(a[2] + (b[2] - a[2]) * k),
    )


def yumusat(x: float) -> float:
    """Kübik yavaşlama. Doğrusal giriş mekanik duruyor, bu yaylanıyor."""
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def yumusak_gecis(x: float) -> float:
    """İki ucu da yumuşak geçiş (smoothstep).

    Vurgunun kelimeye gelip gitmesi bununla yapılıyor: `yumusat` hızlı
    başlayıp yavaşlıyor ve geri dönerken sıçrama gibi görünüyor.
    """
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def alfa_yapistir(
    zemin: Image.Image, katman: Image.Image, konum: tuple[int, int], k: float = 1.0
) -> None:
    """Katmanı `k` saydamlıkla yapıştırır (k=1 tam görünür).

    Alfa kanalı `point` ile ölçekleniyor: 256 girişlik bir tabloyla yapılan bu
    işlem C tarafında dönüyor, piksel piksel Python döngüsü olsaydı tek kare
    saniyeler sürerdi.
    """
    if k <= 0.012:
        return
    if k >= 0.988:
        zemin.paste(katman, konum, katman)
        return
    maske = katman.getchannel("A").point(lambda v, k=k: int(v * k))
    zemin.paste(katman, konum, maske)
