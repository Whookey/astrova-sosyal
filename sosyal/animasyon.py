"""Kare kare animasyon.

Önceki hâl sabit bir karta yavaş bir kırpma hareketi ekliyordu. O animasyon
değil; izleyici ilk saniyede hareketsiz bir yazı görüp kaydırıyor. Burada her
kare ayrı çiziliyor ve ekranda sürekli bir şey oluyor:

  · Yazı sesin peşinden gidiyor — konuşulan kelime o anda vurgulanıyor.
    Reels izleyicilerinin çoğu sesi kapalı başlatıyor; senkron altyazı, sesi
    açmadan da videoyu takip edilebilir kılan tek şey.
  · Sahne başlarken içerik aşağıdan yükselerek ve açılarak giriyor.
  · Arkada yavaş dönen bir burç çemberi, sürüklenen bir ışık ve kayan
    yıldızlar var: kare hiçbir an tamamen durmuyor.

Kareler diske yazılmıyor, ham piksel olarak ffmpeg'e boru üzerinden
veriliyor — kırk beş saniyelik bir video 1350 kare eder ve bunları PNG olarak
yazmak birkaç gigabayt ve dakikalarca disk işi demek.

Hız burada bir tasarım kısıtı. Her karede yeniden çizilen şey ucuz olanlar
(yıldızlar, çember, çubuk); yazı gibi pahalı olanlar sahne başında bir kez
çizilip saklanıyor ve karede yalnızca yapıştırılıyor.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .ayar import ALTIN, ARKA, ARKA_ACIK, FONTLAR, GENISLIK, KARE_HIZI, METIN, METIN_SOLUK, MOR, MOR_ACIK, YUKSEKLIK
from .icerik import Sahne
from .seslendirme import Seslendirme

KALIN = FONTLAR / "PTSans-Bold.ttf"
DUZ = FONTLAR / "PTSans-Regular.ttf"

# Reels arayüzü alttan ~420 px (açıklama, ses adı, düğmeler) ve sağdan ~150 px
# kaplıyor. Yazı bu alanların dışında kalmak zorunda.
KENAR = 96
GUVENLI_UST = 250
GUVENLI_ALT = 430
YAZI_GENISLIGI = GENISLIK - KENAR * 2 - 60

# Sahne geçişi: içerik bu süre boyunca yükselerek ve açılarak giriyor.
GIRIS_SN = 0.32
# Sahneler arası nefes payı. Sesler dip dibe eklendiğinde anlatım robot gibi
# çıkıyor ve sahne değiştiği de anlaşılmıyor.
BOSLUK_SN = 0.18
# Son sahne bittikten sonra kalan kuyruk: video sesle aynı anda kesilince
# izleyici son cümleyi okuyamıyor.
KUYRUK_SN = 0.45


def _font(yol: Path, boyut: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(yol), boyut)


def _yumusat(x: float) -> float:
    """Kübik yavaşlama. Doğrusal giriş mekanik duruyor, bu yaylanıyor."""
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


# ── Değişmeyen katmanlar ────────────────────────────────────


def _arkaplan() -> Image.Image:
    """Videonun tamamı boyunca değişmeyen zemin: dikey geçiş."""
    tuval = Image.new("RGB", (GENISLIK, YUKSEKLIK), ARKA)
    cizim = ImageDraw.Draw(tuval)
    for y in range(YUKSEKLIK):
        oran = y / YUKSEKLIK
        egri = max(0.0, min(1.0, 1 - abs(oran - 0.40) * 1.75))
        renk = tuple(int(ARKA[i] + (ARKA_ACIK[i] - ARKA[i]) * egri) for i in range(3))
        cizim.line([(0, y), (GENISLIK, y)], fill=renk)
    return tuval


def _isik(yaricap: int = 430) -> Image.Image:
    """Sürüklenen mor ışık. Bir kez çizilip her karede taşınıyor.

    Daire tuvalin tamamını doldurmuyor: bulanıklaştırmanın sönümlenecek yere
    ihtiyacı var. Kenara dayanan bir daire bulanıklaştırıldığında kenarda
    alfa yüksek kalıyor ve ekranda yumuşak bir ışık değil keskin kenarlı bir
    kare görünüyor.
    """
    kenar = yaricap * 2
    pay = int(yaricap * 0.42)
    katman = Image.new("L", (kenar, kenar), 0)
    ImageDraw.Draw(katman).ellipse([(pay, pay), (kenar - pay, kenar - pay)], fill=225)
    katman = katman.filter(ImageFilter.GaussianBlur(pay * 0.62))

    renkli = Image.new("RGBA", (kenar, kenar), (92, 66, 200, 0))
    renkli.putalpha(katman)
    return renkli


def _yildizlar() -> list[tuple[int, int, int, int, float]]:
    """Sabit dağılım: her çalıştırma aynı gökyüzü."""
    yildizlar = []
    x, y = 7919, 104729
    for i in range(70):
        x = (x * 1103515245 + 12345) % 2147483648
        y = (y * 1103515245 + 54321) % 2147483648
        yildizlar.append(
            (
                x % GENISLIK,
                y % YUKSEKLIK,
                1 + (i % 3),
                90 + (i * 23) % 140,
                # Farklı hızlar derinlik hissi veriyor; hepsi aynı hızda
                # kaydığında gökyüzü tek parça bir doku gibi duruyor.
                6 + (i % 5) * 4,
            )
        )
    return yildizlar


# ── Sahnenin önceden çizilmiş yazıları ──────────────────────


def _satirlara_bol(
    cizim: ImageDraw.ImageDraw, kelimeler: list[str], yazi: ImageFont.FreeTypeFont, genislik: int
) -> list[list[int]]:
    """Kelime indekslerini satırlara böler."""
    satirlar: list[list[int]] = [[]]
    for i, kelime in enumerate(kelimeler):
        deneme = " ".join(kelimeler[j] for j in satirlar[-1] + [i])
        if satirlar[-1] and cizim.textbbox((0, 0), deneme, font=yazi)[2] > genislik:
            satirlar.append([i])
        else:
            satirlar[-1].append(i)
    return satirlar


def _obek_sinirlari(kelimeler: list[str]) -> list[tuple[int, int]]:
    """Kelimeleri ekranda birlikte duracak öbeklere böler.

    Üçer kelime sayarak bölmek cümleyi ortasından kesiyordu: "uyumlu mu? /
    Herkesin" gibi bir öbek göze yarım bir düşünce gibi geliyor ve okunmuyor.
    Noktalama bir öbeği erken kapatıyor — nokta, soru ve virgül, konuşmada da
    zaten duraklanan yerler.
    """
    sinirlar: list[tuple[int, int]] = []
    bas = 0
    for i, kelime in enumerate(kelimeler):
        boy = i - bas + 1
        son = i == len(kelimeler) - 1
        duraklama = kelime.rstrip().endswith((".", "!", "?", ",", ":", ";", "…"))
        # Tek kelimelik bir öbek ekranda yalnız kalıyor: virgülde ancak
        # ikinci kelimeden sonra bölünüyor.
        if son or boy >= 3 or (duraklama and boy >= 2):
            sinirlar.append((bas, boy))
            bas = i + 1
    return sinirlar


@dataclass
class Parca:
    """Ekranda birlikte duran bir kelime öbeği ve her kelime için hazır kare."""

    ilk: int
    son: int
    kareler: list[Image.Image]
    yukseklik: int


class SahneGorunumu:
    """Bir sahnenin bütün pahalı çizimleri, bir kez yapılmış hâliyle."""

    def __init__(self, sahne: Sahne, ses: Seslendirme, olcu: ImageDraw.ImageDraw):
        self.sahne = sahne
        self.ses = ses
        self.rozet = self._rozet(sahne.baslik) if sahne.baslik else None
        self.buyuk = self._buyuk(sahne.buyuk) if sahne.buyuk else None
        self.parcalar = self._parcalar(olcu)

    # -- rozet --------------------------------------------------
    def _rozet(self, metin: str) -> Image.Image:
        yazi = _font(KALIN, 34)
        olcu = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        kutu = olcu.textbbox((0, 0), metin, font=yazi)
        g, h = kutu[2] - kutu[0] + 60, kutu[3] - kutu[1] + 38
        katman = Image.new("RGBA", (g, h), (0, 0, 0, 0))
        cizim = ImageDraw.Draw(katman)
        cizim.rounded_rectangle(
            [(0, 0), (g - 1, h - 1)], radius=h // 2, fill=(44, 34, 92, 235), outline=MOR, width=2
        )
        cizim.text((30, 15), metin, font=yazi, fill=MOR_ACIK)
        return katman

    # -- büyük başlık -------------------------------------------
    def _buyuk(self, metin: str) -> Image.Image:
        boyut = 118
        yazi = _font(KALIN, boyut)
        olcu = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        satirlar = self._sar(olcu, metin, yazi)
        while len(satirlar) > 3 and boyut > 74:
            boyut -= 8
            yazi = _font(KALIN, boyut)
            satirlar = self._sar(olcu, metin, yazi)

        aralik = int(boyut * 1.16)
        katman = Image.new("RGBA", (YAZI_GENISLIGI, aralik * len(satirlar) + 20), (0, 0, 0, 0))
        cizim = ImageDraw.Draw(katman)
        for i, satir in enumerate(satirlar):
            cizim.text((0, i * aralik), satir, font=yazi, fill=METIN)
        return katman

    @staticmethod
    def _sar(cizim: ImageDraw.ImageDraw, metin: str, yazi: ImageFont.FreeTypeFont) -> list[str]:
        satirlar: list[str] = []
        simdiki = ""
        for kelime in metin.split():
            deneme = f"{simdiki} {kelime}".strip()
            if simdiki and cizim.textbbox((0, 0), deneme, font=yazi)[2] > YAZI_GENISLIGI:
                satirlar.append(simdiki)
                simdiki = kelime
            else:
                simdiki = deneme
        if simdiki:
            satirlar.append(simdiki)
        return satirlar

    # -- altyazı parçaları --------------------------------------
    def _parcalar(self, olcu: ImageDraw.ImageDraw) -> list[Parca]:
        """Altyazıyı üçer kelimelik öbeklere böler ve her kelime için kare çizer.

        Üçer kelime bilinçli: cümlenin tamamı ekranda dururken göz nereye
        bakacağını bilmiyor ve vurgu kayboluyor. Az kelime, büyük punto ve
        sık değişim, sesi kapalı izleyeni de içeride tutuyor.
        """
        kelimeler = [k for k, _, _ in self.ses.kelimeler]
        if not kelimeler:
            return []

        yazi = _font(KALIN, 98)
        vurgu_yazi = _font(KALIN, 98)
        parcalar: list[Parca] = []

        for bas, boy in _obek_sinirlari(kelimeler):
            grup = kelimeler[bas : bas + boy]
            satirlar = _satirlara_bol(olcu, grup, yazi, YAZI_GENISLIGI)
            aralik = 112
            yukseklik = aralik * len(satirlar) + 24

            kareler: list[Image.Image] = []
            for aktif in range(len(grup)):
                katman = Image.new("RGBA", (YAZI_GENISLIGI, yukseklik), (0, 0, 0, 0))
                cizim = ImageDraw.Draw(katman)
                for satir_no, satir in enumerate(satirlar):
                    # Satır ortalanıyor: sola dayalı kısa öbekler ekranın
                    # solunda dengesiz duruyor.
                    genislik = olcu.textbbox(
                        (0, 0), " ".join(grup[i] for i in satir), font=yazi
                    )[2]
                    x = (YAZI_GENISLIGI - genislik) // 2
                    y = satir_no * aralik
                    for i in satir:
                        renk = ALTIN if i == aktif else METIN
                        kullanilan = vurgu_yazi if i == aktif else yazi
                        # Gölge önce: arkadaki yıldızların ya da ışığın üstüne
                        # denk gelen bir kelime gölgesiz okunmuyor ve video
                        # telefonda bulanık görünüyor.
                        cizim.text((x + 3, y + 4), grup[i], font=kullanilan, fill=(6, 5, 16, 190))
                        cizim.text((x, y), grup[i], font=kullanilan, fill=renk)
                        x += olcu.textbbox((0, 0), grup[i] + " ", font=yazi)[2]
                kareler.append(katman)

            parcalar.append(Parca(bas, bas + len(grup) - 1, kareler, yukseklik))

        return parcalar

    @property
    def altyazi_yuvasi(self) -> int:
        """Altyazıya ayrılan sabit yükseklik.

        Öbekten öbeğe satır sayısı değişiyor. Blok gerçek yüksekliğe göre
        ortalansaydı yazı her üç kelimede bir yukarı aşağı zıplardı; yuva
        sabit olunca sahne boyunca aynı hatta duruyor.
        """
        return max((p.yukseklik for p in self.parcalar), default=0)

    @property
    def blok_yuksekligi(self) -> int:
        yukseklik = self.altyazi_yuvasi
        if self.rozet:
            yukseklik += self.rozet.height + 46
        if self.buyuk:
            yukseklik += self.buyuk.height + 44
        return yukseklik

    def aktif_parca(self, yerel: float) -> tuple[Parca, int] | None:
        """O anda konuşulan kelimenin öbeği ve öbek içindeki sırası."""
        if not self.parcalar:
            return None

        sira = 0
        for i, (_, bas, bit) in enumerate(self.ses.kelimeler):
            if yerel >= bas:
                sira = i
            if yerel < bit:
                break

        for parca in self.parcalar:
            if parca.ilk <= sira <= parca.son:
                return parca, sira - parca.ilk
        son = self.parcalar[-1]
        return son, len(son.kareler) - 1


# ── Kare üretimi ────────────────────────────────────────────


def _alfa_yapistir(zemin: Image.Image, katman: Image.Image, konum: tuple[int, int], k: float) -> None:
    """Katmanı `k` saydamlıkla yapıştırır (k=1 tam görünür)."""
    if k <= 0.01:
        return
    if k >= 0.99:
        zemin.paste(katman, konum, katman)
        return
    maske = katman.getchannel("A").point(lambda v, k=k: int(v * k))
    zemin.paste(katman, konum, maske)


def _cember(cizim: ImageDraw.ImageDraw, merkez: tuple[int, int], yaricap: int, aci: float) -> None:
    """Yavaş dönen burç çemberi — arkada duran tek tematik hareket."""
    x, y = merkez
    cizim.ellipse(
        [(x - yaricap, y - yaricap), (x + yaricap, y + yaricap)], outline=(58, 48, 112), width=2
    )
    ic = int(yaricap * 0.86)
    cizim.ellipse([(x - ic, y - ic), (x + ic, y + ic)], outline=(44, 36, 88), width=1)

    for i in range(12):
        t = aci + i * math.pi / 6
        cizim.line(
            [
                (x + math.cos(t) * ic, y + math.sin(t) * ic),
                (x + math.cos(t) * yaricap, y + math.sin(t) * yaricap),
            ],
            fill=(72, 60, 136),
            width=2,
        )


class Sahneleyici:
    """Gönderinin tamamını kare kare üretir."""

    def __init__(self, sahneler: list[Sahne], sesler: list[Seslendirme]):
        if len(sahneler) != len(sesler):
            raise ValueError("Sahne ve ses sayısı eşleşmiyor.")

        self.zemin = _arkaplan()
        self.isik = _isik()
        self.yildizlar = _yildizlar()
        olcu = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        self.gorunumler = [SahneGorunumu(s, ses, olcu) for s, ses in zip(sahneler, sesler)]

        self.baslangiclar: list[float] = []
        t = 0.0
        for ses in sesler:
            self.baslangiclar.append(t)
            t += ses.sure + BOSLUK_SN
        self.toplam = t - BOSLUK_SN + KUYRUK_SN

        self.marka = _font(KALIN, 34)
        self.adres = _font(KALIN, 40)

    def _sahne_bul(self, t: float) -> tuple[int, float]:
        sira = 0
        for i, bas in enumerate(self.baslangiclar):
            if t >= bas:
                sira = i
        return sira, t - self.baslangiclar[sira]

    def kare(self, t: float) -> Image.Image:
        sira, yerel = self._sahne_bul(t)
        gorunum = self.gorunumler[sira]
        tuval = self.zemin.copy()

        # Sürüklenen ışık: yavaş, geniş yörünge.
        ix = int(GENISLIK / 2 + math.sin(t / 5.5) * 220 - self.isik.width / 2)
        iy = int(YUKSEKLIK * 0.42 + math.cos(t / 7.0) * 260 - self.isik.height / 2)
        nabiz = 0.72 + 0.18 * math.sin(t / 2.3)
        _alfa_yapistir(tuval, self.isik, (ix, iy), nabiz)

        cizim = ImageDraw.Draw(tuval)
        _cember(cizim, (GENISLIK // 2, int(YUKSEKLIK * 0.34)), 430, t * 0.06)

        # Kayan yıldızlar: yukarı doğru, farklı hızlarda.
        for x, y, r, parlaklik, hiz in self.yildizlar:
            yy = int((y - t * hiz) % YUKSEKLIK)
            cizim.ellipse(
                [(x - r, yy - r), (x + r, yy + r)],
                fill=(parlaklik, parlaklik, min(255, parlaklik + 50)),
            )

        self._ilerleme(cizim, t)
        cizim.text((KENAR, 96), "ASTROVA", font=self.marka, fill=MOR_ACIK)
        cizim.text((KENAR, YUKSEKLIK - 300), "astro-va.com", font=self.adres, fill=ALTIN)

        # Sahne girişi: içerik aşağıdan yükselerek açılıyor.
        giris = _yumusat(yerel / GIRIS_SN)
        kaydir = int((1 - giris) * 60)

        # Rozet, başlık ve altyazı tek bir blok olarak güvenli alanın ortasına
        # oturuyor. Üstten sabit başlandığında kısa sahnelerde ortada koca bir
        # boşluk kalıyor, uzun sahnelerde de yazı Reels arayüzünün altına
        # giriyordu.
        alan = YUKSEKLIK - GUVENLI_ALT - GUVENLI_UST
        y = GUVENLI_UST + max(0, (alan - gorunum.blok_yuksekligi) // 2)

        if gorunum.rozet:
            _alfa_yapistir(tuval, gorunum.rozet, (KENAR, y + kaydir), giris)
            y += gorunum.rozet.height + 46

        if gorunum.buyuk:
            _alfa_yapistir(tuval, gorunum.buyuk, (KENAR, y + kaydir), giris)
            y += gorunum.buyuk.height + 44

        self._altyazi(tuval, gorunum, yerel, giris, kaydir, y)
        return tuval

    def _ilerleme(self, cizim: ImageDraw.ImageDraw, t: float) -> None:
        """İnce ilerleme çubuğu: "daha ne kadar var" sorusunun cevabı.

        Cevabı göremeyen izleyici kaydırıyor; çubuk tamamlanma oranını ölçülür
        biçimde yukarı çekiyor.
        """
        y = 62
        sol, sag = KENAR, GENISLIK - KENAR
        cizim.rounded_rectangle([(sol, y), (sag, y + 7)], radius=4, fill=(48, 42, 92))
        dolu = sol + int((sag - sol) * min(1.0, t / self.toplam))
        cizim.rounded_rectangle([(sol, y), (max(dolu, sol + 8), y + 7)], radius=4, fill=MOR)

    def _altyazi(
        self,
        tuval: Image.Image,
        gorunum: SahneGorunumu,
        yerel: float,
        giris: float,
        kaydir: int,
        ust: int,
    ) -> None:
        aktif = gorunum.aktif_parca(yerel)
        if not aktif:
            return
        parca, i = aktif

        # Yuvanın içinde ortalanıyor: iki satırlık bir öbekle üç satırlık bir
        # öbek aynı hattı paylaşsın, satır sayısı değişince yazı zıplamasın.
        y = ust + (gorunum.altyazi_yuvasi - parca.yukseklik) // 2
        _alfa_yapistir(tuval, parca.kareler[i], (KENAR + 30, y + kaydir), giris)

    def kareler(self):
        """Videonun bütün kareleri, sırayla."""
        toplam = int(self.toplam * KARE_HIZI)
        for n in range(toplam):
            yield self.kare(n / KARE_HIZI)


def kapak_karesi(sahneleyici: Sahneleyici) -> Image.Image:
    """Reels kapağı: akışta ilk görünen kare, tıklamayı bu belirliyor.

    Girişin ortasından alınıyor — sıfırıncı saniyede yazı henüz açılmamış
    oluyor ve kapak boş çıkıyor.
    """
    return sahneleyici.kare(min(1.1, sahneleyici.toplam / 2))
