"""Hareketli arka plan: koyu neon uzay ve paralaks derinlik.

Önceki hâl tek bir dikey geçişti — bir kez çizilip her karede kopyalanan
hareketsiz bir zemin. Üstünde sürüklenen bir ışık vardı ama zemin duruyordu ve
duran bir zemin telefonda "hareketsiz kare" olarak okunuyor: Reels'te ilk
saniyede verilen karar buna bakıyor, yazıya değil.

Buradaki kurgu beş katman ve hepsi farklı hızda:

    1. Zemin       — mor/lacivert geçiş + uzak yıldızlar. Video karesinden
                     %10 büyük çiziliyor ve her karede biraz kaydırılarak
                     kırpılıyor: kamera ağır ağır geziniyor.
    2. Bulutsular  — üç neon leke (mor, mavi, pembe), geniş yörüngelerde
                     sürükleniyor ve nefes alır gibi parlaklık değiştiriyor.
    3. Parçacıklar — yakın yıldızlar; en hızlı hareket eden katman.
    4. Vinyet      — kenarları karartan sabit örtü. Yazının okunması buna
                     bağlı: neon bir zeminin üstünde beyaz yazı, kenarlarda
                     zemin kararmadığı sürece bulanık görünüyor.

Zodyak çarkı, burç sembolleri ve puan halkası burada değil: onlar sahneye
göre değişiyor ve `sahne_gorsel.py`de duruyor. Arka planın işi ortamı
kurmak, sahneyi anlatmak değil — ikisi aynı yerde olduğunda her video
birbirinin aynısı oluyordu.

Derinlik hissi katmanların **farklı ölçüde** kaymasından geliyor. Kamera sola
kaydığında zemin bir birim, bulutsular bir buçuk, parçacıklar iki buçuk birim
kayıyor. Gözün derinliği okuduğu ipucu tam olarak bu ve tek bir
görüntüyü büyütüp küçültmekle taklit edilemiyor.

Hız burada tasarım kısıtı: 30 saniyelik video 900 kare. Pahalı olan her şey
(bulanıklık, geçiş, parıltı) bir kez çiziliyor ve karede yalnızca
yapıştırılıyor; karede yeniden çizilen şeyler yalnızca çizgi ve daire.
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFilter

from .ayar import (
    ALTIN,
    ARKA,
    ARKA_MAVI,
    ARKA_MOR,
    CIZIM_GENISLIK,
    CIZIM_YUKSEKLIK,
    GENISLIK,
    NEON_CAM,
    NEON_MAVI,
    NEON_MOR,
    NEON_PEMBE,
    YUKSEKLIK,
)
from .cizim import alfa_yapistir, karistir

# Kameranın gezinebileceği pay: çizim tuvali videodan bu kadar büyük.
PAY_X = CIZIM_GENISLIK - GENISLIK
PAY_Y = CIZIM_YUKSEKLIK - YUKSEKLIK

# Katmanların kameraya göre kayma katsayıları. 1.0 zeminle aynı hızda demek;
# büyüdükçe katman öne geliyor.
DERINLIK_BULUTSU = 1.6
DERINLIK_PARCACIK = 2.6



def _rastgele(tohum: int):
    """Tekrarlanabilir sözde rastgelelik.

    Kendi üreteci var çünkü gökyüzü her çalıştırmada aynı olmalı: aynı gün
    iki kez üretilen video birbirinin aynısı olsun, "hangisini paylaştım"
    diye bakmak gerekmesin.
    """
    durum = tohum

    def sonraki() -> float:
        nonlocal durum
        durum = (durum * 1103515245 + 12345) % 2147483648
        return durum / 2147483648

    return sonraki


class Arkaplan:
    """Videonun bütün hareketli zemini. Bir kez kurulup her kare için çağrılır."""

    def __init__(self) -> None:
        self._zemin = self._zemin_kur()
        # Bulutsular bilerek sönük ve kenarlarda: ortası parlak bir zemin,
        # üstündeki beyaz yazıyı yutuyor. Görevleri aydınlatmak değil, karenin
        # köşelerinde renk bırakmak.
        self._bulutsular = [
            # (sprite, merkez x oranı, merkez y oranı, yörünge x, yörünge y,
            #  hız, faz, taban parlaklık)
            (self._bulutsu(NEON_MOR, 470, 120), 0.16, 0.16, 190, 140, 0.062, 0.0, 0.42),
            (self._bulutsu(NEON_MAVI, 430, 110), 0.88, 0.52, 175, 165, 0.048, 2.1, 0.38),
            (self._bulutsu(NEON_PEMBE, 340, 88), 0.62, 0.90, 220, 115, 0.075, 4.2, 0.30),
        ]
        self._parcaciklar = self._parcacik_kur()
        self._parcacik_sprite = {
            renk: self._nokta_parilti(11, renk, 150) for renk in (NEON_CAM, NEON_MOR, ALTIN)
        }
        self._vinyet = self._vinyet_kur()

    # ── Kurulum ─────────────────────────────────────────────

    def _zemin_kur(self) -> Image.Image:
        """Geçiş + uzak yıldızlar, video karesinden büyük tuvalde.

        Geçiş küçük bir tuvalde piksel piksel hesaplanıp büyütülüyor: aynı
        hesabı 2.5 milyon piksel için Python'da yapmak dakikalar sürerdi,
        büyütmeyi ise Pillow C tarafında yapıyor. Geçiş zaten yumuşak bir
        şey; büyütmenin bulanıklığı burada kusur değil, tam olarak istenen.
        """
        kg, ky = 108, 192
        kucuk = Image.new("RGB", (kg, ky))
        pikseller = kucuk.load()

        for y in range(ky):
            v = y / (ky - 1)
            for x in range(kg):
                u = x / (kg - 1)
                # İki ışık kutbu: sol üstte mor, sağ altta derin mavi.
                d_mor = math.hypot((u - 0.30) * 0.78, v - 0.18)
                d_mavi = math.hypot((u - 0.74) * 0.78, v - 0.84)
                k_mor = math.exp(-((d_mor * 2.60) ** 2))
                k_mavi = math.exp(-((d_mavi * 2.40) ** 2))
                renk = karistir(ARKA, ARKA_MOR, k_mor * 0.62)
                pikseller[x, y] = karistir(renk, ARKA_MAVI, k_mavi * 0.55)

        zemin = kucuk.resize((CIZIM_GENISLIK, CIZIM_YUKSEKLIK), Image.BICUBIC)

        # Uzak yıldızlar zemine gömülüyor: kameranın kaydırdığı en yavaş
        # katman bunlar ve ayrı bir katman olsalardı her karede iki yüz daire
        # daha çizilirdi.
        cizim = ImageDraw.Draw(zemin)
        rast = _rastgele(20260829)
        for _ in range(230):
            x = int(rast() * CIZIM_GENISLIK)
            y = int(rast() * CIZIM_YUKSEKLIK)
            p = 55 + int(rast() * 105)
            r = 1 if rast() < 0.82 else 2
            cizim.ellipse([(x - r, y - r), (x + r, y + r)], fill=(p, p, min(255, p + 42)))
        return zemin

    @staticmethod
    def _bulutsu(renk: tuple[int, int, int], yaricap: int, guc: int) -> Image.Image:
        """Bulanık neon leke.

        Daire tuvalin tamamını doldurmuyor: bulanıklaştırmanın sönümlenecek
        yere ihtiyacı var. Kenara dayanan bir daire bulanıklaştırıldığında
        kenarda alfa yüksek kalıyor ve ekranda yumuşak bir ışık değil keskin
        kenarlı bir kare görünüyor.
        """
        kenar = yaricap * 2
        pay = int(yaricap * 0.34)
        maske = Image.new("L", (kenar, kenar), 0)
        ImageDraw.Draw(maske).ellipse([(pay, pay), (kenar - pay, kenar - pay)], fill=guc)
        maske = maske.filter(ImageFilter.GaussianBlur(pay * 0.70))

        katman = Image.new("RGBA", (kenar, kenar), renk + (0,))
        katman.putalpha(maske)
        return katman

    @staticmethod
    def _nokta_parilti(yaricap: int, renk: tuple[int, int, int], guc: int) -> Image.Image:
        kenar = yaricap * 2
        maske = Image.new("L", (kenar, kenar), 0)
        ic = yaricap // 3
        ImageDraw.Draw(maske).ellipse(
            [(yaricap - ic, yaricap - ic), (yaricap + ic, yaricap + ic)], fill=guc
        )
        maske = maske.filter(ImageFilter.GaussianBlur(yaricap * 0.34))
        katman = Image.new("RGBA", (kenar, kenar), renk + (0,))
        katman.putalpha(maske)
        return katman

    @staticmethod
    def _parcacik_kur() -> list[tuple[int, int, int, float, float, tuple[int, int, int]]]:
        """Yakın parçacıklar: en hızlı kayan katman.

        Farklı hızlar derinlik veriyor; hepsi aynı hızda kaydığında gökyüzü
        tek parça bir doku gibi duruyor ve hareket okunmuyor.
        """
        rast = _rastgele(90210)
        renkler = (NEON_CAM, NEON_MOR, ALTIN)
        parcaciklar = []
        for i in range(52):
            parcaciklar.append(
                (
                    int(rast() * GENISLIK),
                    int(rast() * YUKSEKLIK),
                    2 + int(rast() * 3),
                    9 + rast() * 26,          # yukarı kayma hızı (px/sn)
                    rast() * 6.28,            # yanal salınımın fazı
                    renkler[i % 3],
                )
            )
        return parcaciklar

    @staticmethod
    def _vinyet_kur() -> Image.Image:
        """Kenarları karartan sabit örtü.

        Yalnızca estetik değil okunabilirlik meselesi: altyazı beyaz ve neon
        bir zeminin üstünde duruyor. Kenarlar kararmazsa metin, arkasındaki
        bulutsunun parlak yerinde kayboluyor. Üst ve alt ayrıca karartılıyor
        çünkü Reels arayüzü (açıklama, ses adı, düğmeler) tam oralarda.
        """
        kg, ky = 108, 192
        maske = Image.new("L", (kg, ky))
        pikseller = maske.load()
        for y in range(ky):
            v = y / (ky - 1)
            # Üst ve alt bantlar: arayüzün oturduğu yer.
            ust = max(0.0, (0.10 - v) / 0.10)
            alt = max(0.0, (v - 0.80) / 0.20)
            bant = max(ust, alt) ** 1.4
            for x in range(kg):
                u = x / (kg - 1)
                d = math.hypot((u - 0.5) * 1.15, (v - 0.44) * 0.98)
                kenar = max(0.0, min(1.0, (d - 0.24) / 0.36)) ** 1.35
                pikseller[x, y] = int(min(1.0, max(kenar, bant * 0.92)) * 232)

        maske = maske.resize((GENISLIK, YUKSEKLIK), Image.BICUBIC)
        katman = Image.new("RGBA", (GENISLIK, YUKSEKLIK), (3, 2, 12, 0))
        katman.putalpha(maske)
        return katman

    # ── Kare ────────────────────────────────────────────────

    def _kamera(self, t: float) -> tuple[int, int]:
        """Kameranın o andaki konumu. İki farklı periyot: yol hiç tekrarlamıyor."""
        ax = 0.5 + 0.42 * math.sin(t * 0.13)
        ay = 0.5 + 0.42 * math.sin(t * 0.091 + 1.1)
        return int(PAY_X * ax), int(PAY_Y * ay)

    def kare(self, t: float) -> Image.Image:
        kx, ky = self._kamera(t)
        tuval = self._zemin.crop((kx, ky, kx + GENISLIK, ky + YUKSEKLIK))

        # Katmanların kameraya göre ek kayması. Merkezden sapma ölçülüyor ki
        # kamera ortadayken katmanlar da tasarlandıkları yerde dursun.
        sx = kx - PAY_X / 2
        sy = ky - PAY_Y / 2

        self._bulutsulari_ciz(tuval, t, sx, sy)

        cizim = ImageDraw.Draw(tuval)
        self._parcaciklari_ciz(tuval, cizim, t, sx, sy)

        tuval.paste(self._vinyet, (0, 0), self._vinyet)
        return tuval

    def _bulutsulari_ciz(self, tuval: Image.Image, t: float, sx: float, sy: float) -> None:
        for sprite, ox, oy, gx, gy, hiz, faz, taban in self._bulutsular:
            x = GENISLIK * ox + math.sin(t * hiz + faz) * gx - sx * DERINLIK_BULUTSU
            y = YUKSEKLIK * oy + math.cos(t * hiz * 0.8 + faz) * gy - sy * DERINLIK_BULUTSU
            # Nefes: parlaklık yavaşça inip çıkıyor. Sabit parlaklıkta duran
            # bir leke ekranda "arka plan resmi" gibi duruyor.
            nabiz = taban * (0.82 + 0.18 * math.sin(t * hiz * 1.7 + faz))
            alfa_yapistir(
                tuval,
                sprite,
                (int(x - sprite.width / 2), int(y - sprite.height / 2)),
                nabiz,
            )

    def _parcaciklari_ciz(
        self, tuval: Image.Image, cizim: ImageDraw.ImageDraw, t: float, sx: float, sy: float
    ) -> None:
        for x, y, r, hiz, faz, renk in self._parcaciklar:
            px = x + math.sin(t * 0.42 + faz) * 18 - sx * DERINLIK_PARCACIK
            # Yukarı doğru sonsuz akış: alttan çıkıp üstten giriyor.
            py = (y - t * hiz - sy * DERINLIK_PARCACIK) % (YUKSEKLIK + 160) - 80
            if r >= 4:
                sprite = self._parcacik_sprite[renk]
                alfa_yapistir(
                    tuval, sprite, (int(px) - sprite.width // 2, int(py) - sprite.height // 2), 0.7
                )
            cizim.ellipse(
                [(px - r / 2, py - r / 2), (px + r / 2, py + r / 2)],
                fill=karistir(renk, (255, 255, 255), 0.35),
            )
