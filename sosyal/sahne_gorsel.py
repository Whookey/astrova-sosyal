"""Sahne görselleri: her sahnenin kendi kurulumu.

Videonun en büyük eksiği tek tip olmasıydı — otuz saniye boyunca aynı arka
plan, üstünde değişen yazı. Göz ilk beş saniyede her şeyi görüyor ve geri
kalanı yeni bir bilgi getirmiyor.

Burada her sahne türünün kendi görsel kurulumu var ve sahne değiştiğinde
ekrandaki kompozisyon da değişiyor:

    ikili         iki burç sembolü ve aralarındaki bağ — ilişki sahneleri
    tek           tek sembol, çevresinde ters yönde dönen iki yörünge
    cark          on iki sembolün dizildiği dönen zodyak çarkı
    sayi          büyük bir sayı ve onu çeviren dolan halka — uyum puanı
    takimyildizi  noktaların çizilerek birleştiği takımyıldız
    enerji        merkezden yayılan halkalar
    element       burcun elementi (ateş/toprak/hava/su) — iki burçta karşılıklı

Kurulumlar ekranın üst üçte ikisinde duruyor; alt üçte biri altyazının.
Bölünme bilinçli: Reels'te göz önce ortaya, sonra alta bakıyor ve ikisi
üst üste binerse ikisi de okunmuyor.

Semboller `burc_simge.py`den geliyor — emoji değil, çizilen işaretler.
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from .ayar import ALTIN, ARKA, GENISLIK, METIN, NEON_CAM, NEON_MAVI, NEON_MOR, NEON_PEMBE
from .burc_simge import TARIFLER, simge
from .cizim import alfa_yapistir, karistir, yumusak_gecis, yumusat

# Sahnenin oturduğu alan. Altyazı 1180'den sonra başlıyor.
SAHNE_MERKEZ = (GENISLIK // 2, 790)
SAHNE_YARICAP = 360

# Sembol boyutları 6 piksellik basamaklara yuvarlanıyor: sembol çizimi
# önbelleğe alınıyor ve her karede farklı bir boyut istemek önbelleği
# işe yaramaz hâle getirirdi.
BASAMAK = 6


def _boyut(deger: float) -> int:
    return max(24, int(round(deger / BASAMAK) * BASAMAK))


def _simge(burc: str, boyut: float, renk, kalinlik: int = 5) -> Image.Image:
    return simge(burc, _boyut(boyut), renk, kalinlik=kalinlik)


def _yerlestir(tuval: Image.Image, sprite: Image.Image, merkez, alfa: float = 1.0) -> None:
    alfa_yapistir(
        tuval,
        sprite,
        (int(merkez[0] - sprite.width / 2), int(merkez[1] - sprite.height / 2)),
        alfa,
    )


# Burç → element. Görsel bunu `burclar`dan türetiyor; sahneye ayrıca bir alan
# eklemek, her formatın onu doldurmayı hatırlamasını gerektirirdi ve biri
# mutlaka unuturdu.
ELEMENT = {
    "aries": "ates", "leo": "ates", "sagittarius": "ates",
    "taurus": "toprak", "virgo": "toprak", "capricorn": "toprak",
    "gemini": "hava", "libra": "hava", "aquarius": "hava",
    "cancer": "su", "scorpio": "su", "pisces": "su",
}

ELEMENT_ADI = {"ates": "ATEŞ", "toprak": "TOPRAK", "hava": "HAVA", "su": "SU"}

ELEMENT_RENGI = {
    "ates": NEON_PEMBE,
    "toprak": NEON_CAM,
    "hava": ALTIN,
    "su": NEON_MAVI,
}


def _element_ucgeni(cizim, merkez, boyut: int, element: str, renk, kalinlik: int = 6) -> None:
    """Klasik element işareti.

    Ateş yukarı üçgen, su aşağı üçgen; hava ve toprak aynı üçgenlerin
    ortasından bir çizgi geçmiş hâli. Dört işaret de tek bakışta
    birbirinden ayrılıyor ve hiçbiri burç sembollerine benzemiyor —
    ekranın değiştiğini anlatan şey tam olarak bu.
    """
    mx, my = merkez
    yarim = boyut / 2
    yukseklik = boyut * 0.866

    if element in ("ates", "hava"):
        noktalar = [(mx, my - yukseklik / 2), (mx - yarim, my + yukseklik / 2), (mx + yarim, my + yukseklik / 2)]
    else:
        noktalar = [(mx, my + yukseklik / 2), (mx - yarim, my - yukseklik / 2), (mx + yarim, my - yukseklik / 2)]

    cizim.line(noktalar + [noktalar[0]], fill=renk, width=kalinlik, joint="curve")

    # Hava ve toprak, üçgenin ortasından geçen çizgiyle ayrılıyor.
    if element in ("hava", "toprak"):
        genislik = yarim * 0.62
        cizim.line(
            [(mx - genislik, my), (mx + genislik, my)],
            fill=renk,
            width=kalinlik,
        )


class SahneGorseli:
    """Bir sahnenin görsel kurulumunu kare kare çizer."""

    def __init__(self, font_sayi, font_kucuk):
        self.font_sayi = font_sayi
        self.font_kucuk = font_kucuk

    # ── Giriş ───────────────────────────────────────────────

    def ciz(
        self,
        tuval: Image.Image,
        sahne,
        yerel: float,
        mutlak: float,
    ) -> None:
        """`yerel` sahnenin başından beri geçen süre, `mutlak` videonunki."""
        # Sahne kurulumu aşağıdan yükselerek ve büyüyerek giriyor. Sert
        # başlayan bir kurulum, sahne değişimini kesik gösteriyor.
        giris = yumusat(min(1.0, yerel / 0.42))
        cizim = ImageDraw.Draw(tuval)
        kurulum = getattr(self, f"_{sahne.gorsel}", None) or self._enerji
        kurulum(tuval, cizim, sahne, yerel, mutlak, giris)

    # ── Kurulumlar ──────────────────────────────────────────

    def _ikili(self, tuval, cizim, sahne, yerel, t, giris) -> None:
        """İki burç ve aralarındaki bağ.

        İkisi birbirine doğru hafifçe yaklaşıp uzaklaşıyor ve aralarındaki
        bağda ışık gidip geliyor: ilişkinin kendisi görselleşiyor. Sabit
        duran iki sembol yan yana durmuş iki ikon oluyor, ilişki olmuyor.
        """
        burclar = sahne.burclar or ("aries", "libra")
        mx, my = SAHNE_MERKEZ
        nefes = math.sin(t * 0.9) * 14
        ara = 232 + nefes
        boyut = 300 * (0.86 + 0.14 * giris)

        # Aralarındaki bağ: iki yay, biri diğerinin üstünde.
        for yon, renk in ((1, NEON_MOR), (-1, NEON_MAVI)):
            for i in range(22):
                p = i / 21
                x = mx - ara + 2 * ara * p
                y = my + math.sin(p * math.pi) * 52 * yon
                r = 3 + 2.4 * math.sin(p * math.pi)
                parlak = 0.30 + 0.70 * max(
                    0.0, 1 - abs(((t * 0.42 * yon) % 1.0) - p) * 5.5
                )
                cizim.ellipse(
                    [(x - r, y - r), (x + r, y + r)],
                    fill=karistir(ARKA, renk, min(1.0, parlak * giris)),
                )

        sol = _simge(burclar[0], boyut, NEON_CAM)
        sag = _simge(burclar[-1], boyut, NEON_PEMBE)
        _yerlestir(tuval, sol, (mx - ara, my), giris)
        _yerlestir(tuval, sag, (mx + ara, my), giris)

    def _tek(self, tuval, cizim, sahne, yerel, t, giris) -> None:
        """Tek sembol ve çevresinde ters yönlerde dönen iki yörünge."""
        burc = sahne.burclar[0] if sahne.burclar else "aries"
        mx, my = SAHNE_MERKEZ

        for i, (r, hiz, renk) in enumerate(
            ((272, 0.30, NEON_MOR), (330, -0.19, NEON_MAVI))
        ):
            r = int(r * (0.9 + 0.1 * giris))
            cizim.ellipse(
                [(mx - r, my - r), (mx + r, my + r)],
                outline=karistir(ARKA, renk, 0.42 * giris),
                width=2,
            )
            # Yörüngedeki nokta: dönüşün görüldüğü tek yer.
            a = t * hiz + i * 2.1
            px, py = mx + math.cos(a) * r, my + math.sin(a) * r
            cizim.ellipse(
                [(px - 7, py - 7), (px + 7, py + 7)],
                fill=karistir(ARKA, renk, 0.95 * giris),
            )

        nabiz = 1.0 + 0.035 * math.sin(t * 1.6)
        sprite = _simge(burc, 330 * nabiz * (0.85 + 0.15 * giris), NEON_CAM, kalinlik=6)
        _yerlestir(tuval, sprite, (mx, my), giris)

    def _cark(self, tuval, cizim, sahne, yerel, t, giris) -> None:
        """On iki sembolün dizildiği, yavaşça dönen zodyak çarkı.

        Semboller çarkla birlikte dönüyor ama kendileri dönmüyor: dönen bir
        sembol okunmuyor. Sırayla biri öne çıkıyor — çark böylece durağan bir
        süs değil, ilerleyen bir şey oluyor.
        """
        mx, my = SAHNE_MERKEZ
        r = int(SAHNE_YARICAP * (0.92 + 0.08 * giris))
        aci = t * 0.075

        cizim.ellipse(
            [(mx - r, my - r), (mx + r, my + r)],
            outline=karistir(ARKA, NEON_MOR, 0.5 * giris),
            width=3,
        )
        ic = int(r * 0.72)
        cizim.ellipse(
            [(mx - ic, my - ic), (mx + ic, my + ic)],
            outline=karistir(ARKA, NEON_MAVI, 0.30 * giris),
            width=2,
        )

        adlar = list(TARIFLER)
        # Odaklanan burç: sahnede bir burç geçiyorsa o, yoksa sırayla dönüyor.
        odak = None
        if sahne.burclar:
            from .burc_simge import TURKCE_ANAHTAR

            odak = TURKCE_ANAHTAR.get(sahne.burclar[0], sahne.burclar[0])
        sirali = int(t / 1.6) % 12

        for i, ad in enumerate(adlar):
            a = aci + i * math.pi / 6 - math.pi / 2
            x, y = mx + math.cos(a) * r, my + math.sin(a) * r
            secili = ad == odak if odak else i == sirali
            renk = NEON_CAM if secili else NEON_MOR
            boyut = 92 if secili else 62
            sprite = _simge(ad, boyut, renk, kalinlik=4 if secili else 3)
            _yerlestir(tuval, sprite, (x, y), giris * (1.0 if secili else 0.55))

        # Merkezdeki nokta: çarkın ekseni. Boş bir merkez, çarkı delik
        # gösteriyor.
        cizim.ellipse(
            [(mx - 9, my - 9), (mx + 9, my + 9)],
            fill=karistir(ARKA, ALTIN, 0.9 * giris),
        )

    def _sayi(self, tuval, cizim, sahne, yerel, t, giris) -> None:
        """Büyük bir sayı ve onu çeviren, değerine kadar dolan halka.

        Puanı yalnızca söylemek yetmiyor: gözün gördüğü bir sayı, kulağın
        duyduğundan çok daha uzun akılda kalıyor ve ekran görüntüsü
        alınabilir bir kare üretiyor.
        """
        mx, my = SAHNE_MERKEZ
        metin = sahne.sayi or "?"
        r = 232

        try:
            oran = min(1.0, int("".join(c for c in metin if c.isdigit()) or 0) / 100)
        except ValueError:
            oran = 0.7

        # Halka sahne başında dolarak geliyor.
        dolum = yumusak_gecis(min(1.0, yerel / 1.1)) * oran

        cizim.ellipse(
            [(mx - r, my - r), (mx + r, my + r)],
            outline=karistir(ARKA, NEON_MOR, 0.30),
            width=12,
        )
        if dolum > 0.01:
            cizim.arc(
                [(mx - r, my - r), (mx + r, my + r)],
                start=-90,
                end=-90 + 360 * dolum,
                fill=karistir(ARKA, NEON_CAM, 0.95),
                width=12,
            )

        cizim.text(
            (mx, my), metin, font=self.font_sayi, fill=METIN, anchor="mm"
        )

        # Kenarlarda konunun burçları: sayının kime ait olduğu görünsün.
        if len(sahne.burclar) >= 2:
            for yon, burc, renk in (
                (-1, sahne.burclar[0], NEON_CAM),
                (1, sahne.burclar[1], NEON_PEMBE),
            ):
                sprite = _simge(burc, 128, renk, kalinlik=4)
                _yerlestir(tuval, sprite, (mx + yon * (r + 110), my), giris * 0.9)

    def _takimyildizi(self, tuval, cizim, sahne, yerel, t, giris) -> None:
        """Noktaların sırayla birleştiği takımyıldız.

        Çizgi ilerledikçe hikâye de ilerliyor: sahne boyunca ekranda
        tamamlanan bir şey var ve izleyici onun bitmesini bekliyor.
        """
        mx, my = SAHNE_MERKEZ
        # Sahnenin burcuna göre değişen ama her seferinde aynı olan bir desen.
        tohum = sum(ord(c) for c in (sahne.burclar[0] if sahne.burclar else sahne.rozet or "a"))
        durum = tohum * 7919 + 13

        def rast() -> float:
            nonlocal durum
            durum = (durum * 1103515245 + 12345) % 2147483648
            return durum / 2147483648

        # Noktalar rastgele saçılmıyor, yumuşak bir yay boyunca diziliyor ve
        # yaydan sapmaları küçük. Rastgele saçılan noktaları birleştiren
        # çizgi karalama gibi duruyordu; gökyüzündeki takımyıldızlar da
        # birbirini takip eden bir hat çiziyor.
        nokta_sayisi = 6
        genlik = SAHNE_YARICAP * 0.92
        egim = (rast() - 0.5) * 0.9
        noktalar = []
        for i in range(nokta_sayisi):
            p = i / (nokta_sayisi - 1)
            x = mx - genlik + 2 * genlik * p
            # Ana hat: hafif bir S. Üstüne küçük bir sapma biniyor ki hat
            # cetvelle çizilmiş gibi durmasın.
            y = my + math.sin(p * math.pi * 1.35 + egim) * SAHNE_YARICAP * 0.34
            y += (rast() - 0.5) * SAHNE_YARICAP * 0.26
            noktalar.append((x, y))

        ilerleme = yumusak_gecis(min(1.0, yerel / 2.2)) * (len(noktalar) - 1)
        for i in range(len(noktalar) - 1):
            pay = max(0.0, min(1.0, ilerleme - i))
            if pay <= 0:
                break
            x1, y1 = noktalar[i]
            x2, y2 = noktalar[i + 1]
            cizim.line(
                [(x1, y1), (x1 + (x2 - x1) * pay, y1 + (y2 - y1) * pay)],
                fill=karistir(ARKA, NEON_MAVI, 0.62 * giris),
                width=3,
            )

        for i, (x, y) in enumerate(noktalar):
            gorunur = max(0.0, min(1.0, ilerleme - i + 1))
            if gorunur <= 0:
                continue
            r = 6 + 3 * math.sin(t * 2 + i)
            cizim.ellipse(
                [(x - r, y - r), (x + r, y + r)],
                fill=karistir(ARKA, NEON_CAM, gorunur * giris),
            )

        if sahne.burclar:
            sprite = _simge(sahne.burclar[0], 150, NEON_MOR, kalinlik=4)
            _yerlestir(tuval, sprite, (mx, my), giris * 0.55)

    def _element(self, tuval, cizim, sahne, yerel, t, giris) -> None:
        """Burcun elementi. İki burç varsa ikisi karşılıklı.

        Uyum videolarının en çok tekrar eden cümlesi "ateş ile su aynı hızda
        ilerlemiyor" ve o cümle söylenirken ekranda yine burç sembolü
        duruyordu. Element işaretleri hem konuşulan şeyi gösteriyor hem de
        siluet olarak burç sembollerinden tamamen ayrılıyor — sahne
        değiştiğinde ekranın değiştiği anlaşılıyor.
        """
        mx, my = SAHNE_MERKEZ
        burclar = [b for b in sahne.burclar if b in ELEMENT]

        if len(burclar) >= 2:
            elemanlar = [ELEMENT[burclar[0]], ELEMENT[burclar[1]]]
            merkezler = [(mx - 190, my), (mx + 190, my)]
        elif burclar:
            elemanlar = [ELEMENT[burclar[0]]]
            merkezler = [(mx, my)]
        else:
            # Burçsuz sahnede element bilinmiyor: enerji kurulumuna
            # düşülüyor. Boş bir ekran göstermektense bilinen bir şey.
            self._enerji(tuval, cizim, sahne, yerel, t, giris)
            return

        # Nefes alan bir ölçek: sabit duran bir işaret, hareketsiz bir kare.
        nefes = 1.0 + 0.045 * math.sin(t * 1.5)

        for i, (element, merkez) in enumerate(zip(elemanlar, merkezler)):
            renk = ELEMENT_RENGI.get(element, NEON_CAM)
            boyut = int((250 if len(elemanlar) == 1 else 190) * nefes * (0.6 + 0.4 * giris))

            # İşaretin arkasında yavaşça dönen bir halka: derinlik veriyor
            # ve iki işaret yan yanayken hangisine bakıldığını ayırıyor.
            r = int(boyut * 0.78)
            cizim.ellipse(
                [(merkez[0] - r, merkez[1] - r), (merkez[0] + r, merkez[1] + r)],
                outline=karistir(ARKA, renk, 0.22 * giris),
                width=2,
            )

            _element_ucgeni(
                cizim,
                merkez,
                boyut,
                element,
                karistir(ARKA, renk, 0.95 * giris),
                kalinlik=6 if len(elemanlar) == 1 else 5,
            )

            ad = ELEMENT_ADI.get(element, "")
            if ad and self.font_kucuk:
                cizim.text(
                    (merkez[0], merkez[1] + boyut * 0.78),
                    ad,
                    font=self.font_kucuk,
                    fill=karistir(ARKA, renk, 0.8 * giris),
                    anchor="mm",
                )

            # Elementin kendi burç sembolü, işaretin üstünde küçük.
            if i < len(burclar):
                sprite = _simge(burclar[i], 92, karistir(ARKA, METIN, 0.85), kalinlik=4)
                _yerlestir(tuval, sprite, (merkez[0], merkez[1] - boyut * 0.85), giris)

        # İki element arasında gidip gelen ışık: aradaki ilişkiyi anlatıyor.
        #
        # Yol iki işaretin *arasında* kalıyor, merkezden merkeze değil: ilk
        # hâlinde ışık üçgenlerin üstünden geçiyordu ve iki şekli birden
        # bozuyordu. Aradaki boşluk zaten anlatılmak istenen şey — iki
        # elementin arasındaki mesafe.
        if len(merkezler) == 2:
            sol, sag = merkezler
            bosluk = int(190 * 0.62)
            basla = sol[0] + bosluk
            bitir = sag[0] - bosluk
            if bitir > basla:
                evre = (t * 0.5) % 1.0
                x = basla + (bitir - basla) * yumusak_gecis(evre)
                cizim.line(
                    [(basla, my), (bitir, my)],
                    fill=karistir(ARKA, NEON_MOR, 0.30 * giris),
                    width=2,
                )
                for r, k in ((10, 0.9), (18, 0.32)):
                    cizim.ellipse(
                        [(x - r, my - r), (x + r, my + r)],
                        fill=karistir(ARKA, NEON_CAM, k * giris),
                    )

    def _enerji(self, tuval, cizim, sahne, yerel, t, giris) -> None:
        """Merkezden yayılan halkalar. Bir şeyin "açıldığı" sahneler için."""
        mx, my = SAHNE_MERKEZ
        for i in range(4):
            evre = ((t * 0.34) + i * 0.25) % 1.0
            r = int(70 + evre * (SAHNE_YARICAP - 40))
            solma = (1 - evre) ** 1.4
            cizim.ellipse(
                [(mx - r, my - r), (mx + r, my + r)],
                outline=karistir(
                    ARKA, NEON_MOR if i % 2 else NEON_MAVI, 0.55 * solma * giris
                ),
                width=3,
            )

        if sahne.burclar:
            sprite = _simge(sahne.burclar[0], 220, NEON_CAM, kalinlik=5)
            _yerlestir(tuval, sprite, (mx, my), giris)
        else:
            # Burç yoksa merkeze bir ışık çekirdeği: boş bir merkez sahneyi
            # eksik gösteriyor.
            for r, k in ((54, 0.85), (34, 1.0)):
                cizim.ellipse(
                    [(mx - r, my - r), (mx + r, my + r)],
                    fill=karistir(ARKA, NEON_CAM, k * 0.55 * giris),
                )
