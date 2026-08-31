"""On iki burç sembolü — vektörden çizilen, neon ışıklı işaretler.

Emoji kullanılmadı ve kullanılamaz: ♈ karakteri her telefonda başka bir
tasarımla, çoğu zaman renkli ve yuvarlak bir kutunun içinde çiziliyor. Videoda
görünen şey markanın değil, işletim sisteminin tasarımı olurdu. Font olarak
gömmek de çözmüyor — sembolü büyütünce ince kalıyor, neon ışık verilemiyor ve
hareket ettirilemiyor.

Bu yüzden her sembol burada bir çizim tarifi: 100x100'lük bir kutuda yaylar ve
çizgiler. Tarif istenen boyutta, istenen renkte ve istenen kalınlıkta
çiziliyor; çevresine kendi maskesinden bir parıltı açılıyor. Sonuç, videonun
geri kalanıyla aynı dili konuşan bir işaret.

Kenar yumuşatma dört kat büyük çizip küçültmekle yapılıyor: Pillow'un çizim
işlevleri kenar yumuşatmıyor ve büyütülmüş bir yay, video sıkıştırmasından
sonra tırtıklı görünüyor.
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFilter

from .cizim import karistir

# Çizim tarifleri. Hepsi 0-100 kutusunda; ölçek çizim anında veriliyor.
#
#   ("yay", cx, cy, r, bas_derece, bit_derece)   saat yönünde, 0 = saat 3
#   ("cizgi", x1, y1, x2, y2)
#   ("nokta", cx, cy, r)                          dolu daire
#
# Şekiller klasik astroloji sembollerinin sadeleştirilmiş hâli: telefon
# ekranında 150 piksellik bir işaret, süslemeyi zaten göstermiyor.
TARIFLER: dict[str, list[tuple]] = {
    # Koç — iki boynuz, ortada gövde
    "aries": [
        ("yay", 33, 52, 17, 180, 360),
        ("yay", 67, 52, 17, 180, 360),
        ("cizgi", 50, 52, 50, 88),
    ],
    # Boğa — daire ve üstüne oturan boynuzlar
    "taurus": [
        ("yay", 50, 66, 19, 0, 360),
        ("yay", 50, 28, 22, 0, 180),
    ],
    # İkizler — iki gövde, üstte ve altta bağ
    "gemini": [
        ("cizgi", 28, 24, 72, 24),
        ("cizgi", 28, 84, 72, 84),
        ("cizgi", 38, 24, 38, 84),
        ("cizgi", 62, 24, 62, 84),
    ],
    # Yengeç — birbirine ters iki kıskaç
    "cancer": [
        ("nokta", 36, 38, 8),
        ("yay", 36, 38, 20, 180, 350),
        ("nokta", 64, 66, 8),
        ("yay", 64, 66, 20, 0, 170),
    ],
    # Aslan — halka ve ondan çıkıp kıvrılan kuyruk
    "leo": [
        ("yay", 34, 72, 14, 0, 360),
        ("yay", 52, 46, 22, 130, 340),
        ("yay", 76, 52, 14, 250, 80),
    ],
    # Başak — üç ayak, sonuncusu kıvrık
    "virgo": [
        ("cizgi", 24, 32, 24, 82),
        ("yay", 33, 32, 9, 180, 350),
        ("cizgi", 42, 32, 42, 82),
        ("yay", 51, 32, 9, 180, 350),
        ("cizgi", 60, 32, 60, 74),
        ("yay", 60, 66, 13, 290, 130),
    ],
    # Terazi — kefe çizgisi ve üstünde kubbe
    "libra": [
        ("cizgi", 20, 76, 80, 76),
        ("cizgi", 20, 58, 36, 58),
        ("cizgi", 64, 58, 80, 58),
        ("yay", 50, 58, 14, 180, 360),
    ],
    # Akrep — Başak'ın kardeşi, sonunda iğne
    "scorpio": [
        ("cizgi", 22, 32, 22, 82),
        ("yay", 31, 32, 9, 180, 350),
        ("cizgi", 40, 32, 40, 82),
        ("yay", 49, 32, 9, 180, 350),
        ("cizgi", 58, 32, 58, 74),
        ("cizgi", 58, 74, 80, 86),
        ("cizgi", 80, 86, 66, 86),
        ("cizgi", 80, 86, 80, 72),
    ],
    # Yay — ok ve gövdesini kesen çubuk
    "sagittarius": [
        ("cizgi", 24, 84, 80, 28),
        ("cizgi", 80, 28, 56, 30),
        ("cizgi", 80, 28, 78, 52),
        ("cizgi", 38, 54, 62, 70),
    ],
    # Oğlak — keçi boynuzu ve ucunda balık kuyruğu
    "capricorn": [
        ("cizgi", 24, 30, 36, 72),
        ("cizgi", 36, 72, 44, 40),
        ("yay", 54, 40, 10, 180, 360),
        ("cizgi", 64, 40, 64, 56),
        ("yay", 55, 58, 10, 0, 300),
    ],
    # Kova — iki dalga
    "aquarius": [
        ("cizgi", 20, 46, 35, 33),
        ("cizgi", 35, 33, 50, 46),
        ("cizgi", 50, 46, 65, 33),
        ("cizgi", 65, 33, 80, 46),
        ("cizgi", 20, 68, 35, 55),
        ("cizgi", 35, 55, 50, 68),
        ("cizgi", 50, 68, 65, 55),
        ("cizgi", 65, 55, 80, 68),
    ],
    # Balık — sırt sırta iki yay, ortada bağ
    "pisces": [
        ("yay", 58, 54, 26, 130, 230),
        ("yay", 42, 54, 26, 310, 50),
        ("cizgi", 30, 54, 70, 54),
    ],
}

# Sitedeki burç anahtarları bu adlarla geliyor; Türkçe ada göre de aranabilsin.
TURKCE_ANAHTAR = {
    "Koç": "aries",
    "Boğa": "taurus",
    "İkizler": "gemini",
    "Yengeç": "cancer",
    "Aslan": "leo",
    "Başak": "virgo",
    "Terazi": "libra",
    "Akrep": "scorpio",
    "Yay": "sagittarius",
    "Oğlak": "capricorn",
    "Kova": "aquarius",
    "Balık": "pisces",
}

# Dört katına çizip küçültmek: Pillow kenar yumuşatmıyor ve yayın tırtığı
# video sıkıştırmasından sonra daha da belirginleşiyor.
ORNEKLEME = 4

_onbellek: dict[tuple, Image.Image] = {}


def _yay_ciz(
    cizim: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r: float,
    bas: float,
    bit: float,
    renk,
    kalinlik: int,
) -> None:
    cizim.arc(
        [(cx - r, cy - r), (cx + r, cy + r)],
        start=bas,
        end=bit if bit > bas else bit + 360,
        fill=renk,
        width=kalinlik,
    )


def _maske_ciz(anahtar: str, boyut: int, kalinlik: int) -> Image.Image:
    """Sembolün tek kanallı çizimi. Renk ve parıltı bunun üstüne biniyor."""
    tarif = TARIFLER[anahtar]
    b = boyut * ORNEKLEME
    k = max(2, kalinlik * ORNEKLEME)
    maske = Image.new("L", (b, b), 0)
    cizim = ImageDraw.Draw(maske)
    olcek = b / 100

    for parca in tarif:
        tur = parca[0]
        if tur == "yay":
            _, cx, cy, r, bas, bit = parca
            _yay_ciz(cizim, cx * olcek, cy * olcek, r * olcek, bas, bit, 255, k)
        elif tur == "cizgi":
            _, x1, y1, x2, y2 = parca
            cizim.line(
                [(x1 * olcek, y1 * olcek), (x2 * olcek, y2 * olcek)], fill=255, width=k
            )
            # Uçlara yuvarlak kapak: Pillow'un çizgisi köşeli bitiyor ve iki
            # çizginin birleştiği yerde çentik kalıyor.
            for x, y in ((x1, y1), (x2, y2)):
                yr = k / 2
                cizim.ellipse(
                    [
                        (x * olcek - yr, y * olcek - yr),
                        (x * olcek + yr, y * olcek + yr),
                    ],
                    fill=255,
                )
        elif tur == "nokta":
            _, cx, cy, r = parca
            cizim.ellipse(
                [
                    ((cx - r) * olcek, (cy - r) * olcek),
                    ((cx + r) * olcek, (cy + r) * olcek),
                ],
                fill=255,
            )

    return maske.resize((boyut, boyut), Image.LANCZOS)


def simge(
    burc: str,
    boyut: int,
    renk: tuple[int, int, int],
    kalinlik: int = 4,
    parilti: float = 1.0,
) -> Image.Image:
    """Bir burç sembolünü neon ışıklı, saydam zeminli resim olarak verir.

    `burc` hem site anahtarı ("virgo") hem Türkçe ad ("Başak") olabilir.
    Aynı istek ikinci kez geldiğinde çizim tekrarlanmıyor: bir videoda aynı
    sembol yüzlerce karede kullanılıyor.
    """
    anahtar = TURKCE_ANAHTAR.get(burc, burc)
    if anahtar not in TARIFLER:
        anahtar = "aries"

    onbellek_anahtari = (anahtar, boyut, renk, kalinlik, round(parilti, 2))
    hazir = _onbellek.get(onbellek_anahtari)
    if hazir is not None:
        return hazir

    pay = int(boyut * 0.22)
    tuval = Image.new("RGBA", (boyut + pay * 2, boyut + pay * 2), (0, 0, 0, 0))
    maske = _maske_ciz(anahtar, boyut, kalinlik)

    if parilti > 0:
        hale = Image.new("L", tuval.size, 0)
        hale.paste(maske, (pay, pay))
        hale = hale.filter(ImageFilter.GaussianBlur(boyut * 0.055))
        hale = hale.point(lambda v: int(min(255, v * 1.9 * parilti)))
        katman = Image.new("RGBA", tuval.size, renk + (0,))
        katman.putalpha(hale)
        tuval.alpha_composite(katman)

    keskin = Image.new("RGBA", tuval.size, karistir(renk, (255, 255, 255), 0.30) + (0,))
    tam = Image.new("L", tuval.size, 0)
    tam.paste(maske, (pay, pay))
    keskin.putalpha(tam)
    tuval.alpha_composite(keskin)

    _onbellek[onbellek_anahtari] = tuval
    return tuval


def cark_simgeleri(
    yaricap: int, boyut: int, renk: tuple[int, int, int]
) -> list[tuple[str, float, float]]:
    """Zodyak çarkında on iki sembolün açı ve yarıçap konumu.

    Sıra gerçek zodyak sırası: Koç'tan Balık'a. Çark dönerken semboller de
    onunla dönüyor, yani konumları açıya göre veriliyor.
    """
    sira = list(TARIFLER)
    return [(ad, i * math.pi / 6, yaricap) for i, ad in enumerate(sira)]
