"""Sahne kareleri: dikey görseller.

Tasarım kararı tek cümlede: paylaşım siteye benzemeli. Instagram'dan gelen kişi
astro-va.com'u açtığında aynı yerde olduğunu anlamalı, yoksa tıklama bir
ziyarete dönüşmüyor. Bu yüzden palet, yazı tipi ve dil sitenin kendisiyle
birebir aynı — renkler app/globals.css'ten, yazı tipi raporların PDF'inden.

Görseller Pillow ile çiziliyor; tarayıcı açıp ekran görüntüsü almak on kat ağır
ve bu makinede kurulu bir tarayıcıya bağımlı olurdu.

Kareler videodan %10 büyük: kurgudaki yavaş kamera gezinmesi bu payı kırpıyor.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .ayar import (
    ALTIN,
    ARKA,
    ARKA_ACIK,
    CIZIM_GENISLIK,
    CIZIM_YUKSEKLIK,
    FONTLAR,
    METIN,
    METIN_SOLUK,
    MOR,
    MOR_ACIK,
)
from .icerik import Sahne

KALIN = FONTLAR / "PTSans-Bold.ttf"
DUZ = FONTLAR / "PTSans-Regular.ttf"

# Reels arayüzü alttan ~380 px (açıklama, ses adı, düğmeler) ve sağdan ~150 px
# kaplıyor. Metin bu alanların dışında kalmak zorunda; kalmazsa telefonda
# okunmuyor ve masaüstü önizlemede fark edilmiyor.
#
# Kenarlar ayrıca kurgudaki kamera gezinmesinin kaydırdığı kadar daha içeride:
# gezinme kareyi en fazla GEZINME_X / GEZINME_Y kadar kaydırıyor ve pay
# bırakılmazsa metin bu salınımın uç noktasında ekranın kenarına dayanıyor.
GEZINME_X = (CIZIM_GENISLIK - 1080) // 2 * 45 // 100
GEZINME_Y = (CIZIM_YUKSEKLIK - 1920) // 2 * 45 // 100

KENAR = int(CIZIM_GENISLIK * 0.11)
GUVENLI_UST = int(CIZIM_YUKSEKLIK * 0.16)
GUVENLI_ALT = int(CIZIM_YUKSEKLIK * 0.21)
# Marka ve ilerleme çubuğu, kırpma en yukarı kaydığında bile ekranda kalmalı.
UST_SERIT = (CIZIM_YUKSEKLIK - 1920) // 2 + GEZINME_Y + 36
YAZI_GENISLIGI = CIZIM_GENISLIK - KENAR * 2 - int(CIZIM_GENISLIK * 0.08)


def _font(yol: Path, boyut: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(yol), boyut)


def _arkaplan() -> Image.Image:
    """Sitenin koyu moru: üstten alta doğru açılan bir geçiş ve yumuşak bir ışık."""
    tuval = Image.new("RGB", (CIZIM_GENISLIK, CIZIM_YUKSEKLIK), ARKA)
    cizim = ImageDraw.Draw(tuval)

    for y in range(CIZIM_YUKSEKLIK):
        oran = y / CIZIM_YUKSEKLIK
        # Ortada en açık, iki uçta koyu: metin ortada duruyor ve en çok
        # kontrastı orada istiyoruz. Tek yönlü geçişte alt yarı bomboş
        # görünüyordu.
        egri = 1 - abs(oran - 0.42) * 1.9
        egri = max(0.0, min(1.0, egri))
        renk = tuple(int(ARKA[i] + (ARKA_ACIK[i] - ARKA[i]) * egri) for i in range(3))
        cizim.line([(0, y), (CIZIM_GENISLIK, y)], fill=renk)

    # Mor halo. Ayrı bir katmanda çizilip bulanıklaştırılıyor: doğrudan çizilen
    # bir daire keskin kenarıyla ucuz duruyor.
    halo = Image.new("RGB", (CIZIM_GENISLIK, CIZIM_YUKSEKLIK), (0, 0, 0))
    ImageDraw.Draw(halo).ellipse(
        [(-240, int(CIZIM_YUKSEKLIK * 0.12)), (CIZIM_GENISLIK + 240, int(CIZIM_YUKSEKLIK * 0.82))],
        fill=(44, 31, 100),
    )
    halo = halo.filter(ImageFilter.GaussianBlur(200))
    return Image.blend(tuval, Image.blend(tuval, halo, 0.5), 0.9)


def _yildizlar(tuval: Image.Image, tohum: int) -> None:
    """Sabit bir dağılımla yıldızlar. Rastgelelik yok: her çalıştırma aynı kare."""
    cizim = ImageDraw.Draw(tuval)
    x, y = tohum * 7919 % 1000 + 1, tohum * 104729 % 1000 + 1
    for i in range(52):
        # Basit doğrusal eşleme: kütüphane çekmeden dağılmış ama tekrar
        # üretilebilir konumlar.
        x = (x * 1103515245 + 12345) % 2147483648
        y = (y * 1103515245 + 54321) % 2147483648
        px = x % CIZIM_GENISLIK
        py = y % CIZIM_YUKSEKLIK
        r = 1 + (i % 3)
        parlaklik = 80 + (i * 17) % 120
        cizim.ellipse(
            [(px - r, py - r), (px + r, py + r)],
            fill=(parlaklik, parlaklik, min(255, parlaklik + 45)),
        )


def _marka(cizim: ImageDraw.ImageDraw) -> None:
    """Üstte marka, altta adres. Video nereye yönlendirdiğini her karede söylemeli."""
    cizim.text((KENAR, UST_SERIT + 44), "ASTROVA", font=_font(KALIN, 40), fill=MOR_ACIK)
    cizim.text(
        (KENAR, CIZIM_YUKSEKLIK - GUVENLI_ALT + 40),
        "astro-va.com",
        font=_font(KALIN, 48),
        fill=ALTIN,
    )


def _ilerleme(cizim: ImageDraw.ImageDraw, sira: int, toplam: int) -> None:
    """İnce ilerleme çubuğu.

    Reels'te izleyici "daha ne kadar var" sorusunun cevabını göremediğinde
    kaydırıyor. Çubuk o cevabı veriyor ve tamamlanma oranını ölçülebilir
    biçimde yukarı çekiyor.
    """
    if toplam < 2:
        return
    y = UST_SERIT
    sol, sag = KENAR, CIZIM_GENISLIK - KENAR
    cizim.rounded_rectangle([(sol, y), (sag, y + 8)], radius=4, fill=(48, 42, 92))
    dolu = sol + int((sag - sol) * ((sira + 1) / toplam))
    cizim.rounded_rectangle([(sol, y), (dolu, y + 8)], radius=4, fill=MOR)


def _rozet(cizim: ImageDraw.ImageDraw, metin: str, y: int) -> int:
    """Küçük etiket kutusu — sahnenin ne olduğunu bir bakışta söyler."""
    font = _font(KALIN, 34)
    kutu = cizim.textbbox((0, 0), metin, font=font)
    genislik = kutu[2] - kutu[0] + 56
    yukseklik = kutu[3] - kutu[1] + 34
    cizim.rounded_rectangle(
        [(KENAR, y), (KENAR + genislik, y + yukseklik)],
        radius=yukseklik // 2,
        fill=(38, 30, 78),
        outline=MOR,
        width=2,
    )
    cizim.text((KENAR + 28, y + 14), metin, font=font, fill=MOR_ACIK)
    return yukseklik


def sahne_karesi(sahne: Sahne, sira: int, toplam: int, hedef: Path) -> Path:
    """Bir sahnenin tek karesi. Video bu karelerin sıralanmasından ibaret."""
    tuval = _arkaplan()
    _yildizlar(tuval, sira + 1)
    cizim = ImageDraw.Draw(tuval)
    _marka(cizim)
    _ilerleme(cizim, sira, toplam)

    # Satır sayısına göre punto: iki satırlık bir sahne ile beş satırlık bir
    # sahne aynı puntoda yazıldığında biri boş, diğeri sıkışık görünüyor.
    satir_sayisi = max(1, len(sahne.satirlar))
    boyut = 92 if satir_sayisi <= 2 else 78 if satir_sayisi <= 4 else 64

    # Sonra ölçüp küçült. Satır sayısı iyi bir tahmin ama kelime uzunluğunu
    # bilmiyor: "Bugün hızlanmak yerine" ile "Ay ve Mars" iki satır sayılıyor,
    # biri sığıyor diğeri kenara dayanıyor. Kenara dayanan yazı telefonda
    # kesik görünüyor ve masaüstünde fark edilmiyor.
    font = _font(KALIN, boyut)
    while boyut > 40 and sahne.satirlar:
        en_genis = max(cizim.textbbox((0, 0), s, font=font)[2] for s in sahne.satirlar)
        if en_genis <= YAZI_GENISLIGI:
            break
        boyut -= 4
        font = _font(KALIN, boyut)

    aralik = int(boyut * 1.34)

    rozet_yuksekligi = 0
    if sahne.baslik:
        # Ölçmek için geçici çizim yapılmıyor; yükseklik yazı tipinden çıkıyor.
        kutu = cizim.textbbox((0, 0), sahne.baslik, font=_font(KALIN, 34))
        rozet_yuksekligi = kutu[3] - kutu[1] + 34 + 46

    vurgu_yuksekligi = 76 if sahne.vurgu else 0
    blok = rozet_yuksekligi + satir_sayisi * aralik + vurgu_yuksekligi

    # Metin bloğu güvenli alanın ortasına oturuyor. Üstten sabit başladığında
    # kısa sahnelerin altında koca bir boşluk kalıyordu.
    alan_ust = GUVENLI_UST
    alan_alt = CIZIM_YUKSEKLIK - GUVENLI_ALT
    y = max(alan_ust, alan_ust + ((alan_alt - alan_ust) - blok) // 2)

    if sahne.baslik:
        y += _rozet(cizim, sahne.baslik, y) + 46

    for satir in sahne.satirlar:
        cizim.text((KENAR, y), satir, font=font, fill=METIN)
        y += aralik

    if sahne.vurgu:
        y += 26
        cizim.text((KENAR, y), sahne.vurgu, font=_font(DUZ, 46), fill=METIN_SOLUK)

    hedef.parent.mkdir(parents=True, exist_ok=True)
    tuval.save(hedef, "PNG")
    return hedef


def kapak(gonderi_basligi: str, alt_satir: str, hedef: Path) -> Path:
    """Reel kapağı — akışta ilk görünen kare, tıklamayı bu belirliyor."""
    tuval = _arkaplan()
    _yildizlar(tuval, 99)
    cizim = ImageDraw.Draw(tuval)
    _marka(cizim)

    satirlar = gonderi_basligi.split("\n")
    font = _font(KALIN, 112)
    aralik = 136
    blok = len(satirlar) * aralik + 90
    y = (CIZIM_YUKSEKLIK - blok) // 2

    for satir in satirlar:
        cizim.text((KENAR, y), satir, font=font, fill=METIN)
        y += aralik

    cizim.text((KENAR, y + 24), alt_satir, font=_font(DUZ, 52), fill=ALTIN)

    hedef.parent.mkdir(parents=True, exist_ok=True)
    tuval.save(hedef, "PNG")
    return hedef


__all__ = ["sahne_karesi", "kapak", "YAZI_GENISLIGI"]
