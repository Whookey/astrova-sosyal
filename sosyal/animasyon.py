"""Kare kare kurgu: arka plan, sahne görseli, rozet ve altyazı bir arada.

Karenin bölünmesi bilinçli ve videonun tamamında sabit:

    üst şerit    ilerleme çubuğu, marka, adres
    orta alan    sahnenin görseli — burç sembolleri, çark, puan halkası
    alt şerit    altyazı

Sabit olması hikâyeyi taşıyor: göz her sahnede aynı yerde arıyor, kompozisyon
değişmiyor, değişen şey içerik oluyor. Önceki hâlde altyazı karenin ortasında
duruyordu ve görselle aynı alanı paylaşıyordu; ikisi de okunmuyordu.

Altyazı Instagram'ın güvenli alanının içinde: alttan 430 piksel açıklama, ses
adı ve düğmelerin; sağdan 176 piksel beğen/yorum/paylaş sütununun. Bu
alanlara giren yazı telefonda hiç görünmüyor.

Vurgu **sakin**: konuşulan kelime beyazdan neon camgöbeğine dönüyor, o kadar.
Sıçrayan, büyüyüp küçülen, dönen yazı bir dönem trend oldu ve bugün ucuz
duruyor; profesyonel altyazının işi okunmak, gösteri yapmak değil.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .altyazi import bolumle, satirlara_bol
from .arkaplan import Arkaplan
from .ayar import (
    ALTIN,
    ARKA,
    FONTLAR,
    GENISLIK,
    KARE_HIZI,
    METIN,
    NEON_CAM,
    NEON_MOR,
    YUKSEKLIK,
)
from .cizim import alfa_yapistir, karistir, yumusak_gecis, yumusat
from .icerik import Sahne
from .sahne_gorsel import SahneGorseli
from .seslendirme import Seslendirme

KALIN = FONTLAR / "PTSans-Bold.ttf"

# Instagram güvenli alanı.
KENAR = 96
SAG_PAY = 176
YAZI_GENISLIGI = GENISLIK - KENAR - SAG_PAY

# Altyazı bloğunun alt kenarı. Bunun altı Instagram'ın: açıklama, ses adı,
# düğmeler. Blok buradan yukarı doğru büyüyor.
ALTYAZI_TABAN = YUKSEKLIK - 452
ALTYAZI_PUNTO = 80
SATIR_ARALIGI = 100

# Kelime resminin çevresindeki boşluk: parıltı ve gölgenin sönümleneceği yer.
PARILTI_PAYI = 30

# Sahne geçişi ve öbek geçişi. İkisi de kısa: uzun geçiş, otuz saniyelik bir
# videoda toplamda saniyeler yiyor ve video yavaş hissettiriyor.
GIRIS_SN = 0.34
OBEK_GIRIS_SN = 0.14
# Sahneler arası nefes payı. Sesler dip dibe eklendiğinde anlatım robot gibi
# çıkıyor ve sahne değiştiği de anlaşılmıyor.
BOSLUK_SN = 0.16
# Son sahne bittikten sonra kalan kuyruk: video sesle aynı anda kesilince
# izleyici son cümleyi okuyamıyor ve çağrı havada kalıyor.
KUYRUK_SN = 0.60

# Vurgunun kelimeye girip çıkma süreleri.
VURGU_GIRIS = 0.08
VURGU_CIKIS = 0.18


def _font(boyut: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(KALIN), boyut)


def _yazi_sprite(
    metin: str,
    yazi: ImageFont.FreeTypeFont,
    renk: tuple[int, int, int],
    parilti: tuple[int, int, int] | None = None,
    parilti_gucu: float = 1.0,
) -> Image.Image:
    """Bir kelimeyi kendi küçük resmine çizer.

    Dikey hizalama `anchor="la"` ile: mürekkep kutusuna göre hizalansaydı "ağ"
    ile "ilk" aynı satırda farklı yüksekliklerde dururdu.

    Gölge her zaman var — kelime arkasındaki sembolün ya da bulutsunun üstüne
    denk geldiğinde gölgesiz okunmuyor.
    """
    genislik = int(yazi.getlength(metin))
    cikinti, dip = yazi.getmetrics()
    yukseklik = cikinti + dip

    sprite = Image.new(
        "RGBA", (genislik + PARILTI_PAYI * 2, yukseklik + PARILTI_PAYI * 2), (0, 0, 0, 0)
    )

    if parilti:
        maske = Image.new("L", sprite.size, 0)
        ImageDraw.Draw(maske).text(
            (PARILTI_PAYI, PARILTI_PAYI),
            metin,
            font=yazi,
            fill=int(210 * parilti_gucu),
            anchor="la",
        )
        maske = maske.filter(ImageFilter.GaussianBlur(12))
        katman = Image.new("RGBA", sprite.size, parilti + (0,))
        katman.putalpha(maske)
        sprite.alpha_composite(katman)

    cizim = ImageDraw.Draw(sprite)
    cizim.text(
        (PARILTI_PAYI + 3, PARILTI_PAYI + 4), metin, font=yazi, fill=(3, 2, 12, 215), anchor="la"
    )
    cizim.text((PARILTI_PAYI, PARILTI_PAYI), metin, font=yazi, fill=renk, anchor="la")
    return sprite


@dataclass
class AltyaziKelime:
    """Altyazıdaki tek kelime: iki hâli, yeri ve konuşulduğu an."""

    sade: Image.Image
    vurgu: Image.Image
    x: int
    y: int
    bas: float
    bit: float


@dataclass
class AltyaziBolumu:
    """Ekranda bir anda duran öbek."""

    kelimeler: list[AltyaziKelime]
    yukseklik: int
    bas: float
    bit: float
    # Öbeğin düz metni: SRT dosyası ve denetim için.
    yazi: str = ""


class SahneGorunumu:
    """Bir sahnenin pahalı çizimleri, bir kez yapılmış hâliyle."""

    def __init__(self, sahne: Sahne, ses: Seslendirme, yazi: ImageFont.FreeTypeFont):
        self.sahne = sahne
        self.ses = ses
        self.rozet = self._rozet(sahne.rozet) if sahne.rozet else None
        self.bolumler = self._bolumler(yazi)

    # -- rozet --------------------------------------------------
    def _rozet(self, metin: str) -> Image.Image:
        """Sahnenin üstündeki etiket: neon çerçeveli hap.

        Sesi kapalı izleyen için sahnenin ne hakkında olduğunu tek kelimede
        söyleyen şey bu; altyazıdan önce okunuyor.
        """
        yazi = _font(36)
        olcu = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        kutu = olcu.textbbox((0, 0), metin, font=yazi)
        g, h = kutu[2] - kutu[0] + 68, kutu[3] - kutu[1] + 42

        pay = 20
        katman = Image.new("RGBA", (g + pay * 2, h + pay * 2), (0, 0, 0, 0))

        maske = Image.new("L", katman.size, 0)
        ImageDraw.Draw(maske).rounded_rectangle(
            [(pay, pay), (pay + g - 1, pay + h - 1)], radius=h // 2, outline=170, width=4
        )
        maske = maske.filter(ImageFilter.GaussianBlur(7))
        parilti = Image.new("RGBA", katman.size, NEON_MOR + (0,))
        parilti.putalpha(maske)
        katman.alpha_composite(parilti)

        cizim = ImageDraw.Draw(katman)
        cizim.rounded_rectangle(
            [(pay, pay), (pay + g - 1, pay + h - 1)],
            radius=h // 2,
            fill=(20, 11, 48, 220),
            outline=NEON_MOR,
            width=2,
        )
        cizim.text(
            (pay + g / 2, pay + h / 2),
            metin,
            font=yazi,
            fill=karistir(METIN, NEON_MOR, 0.30),
            anchor="mm",
        )
        return katman

    # -- altyazı ------------------------------------------------
    def _bolumler(self, yazi: ImageFont.FreeTypeFont) -> list[AltyaziBolumu]:
        """Cümleyi anlam öbeklerine böler ve her kelimeyi iki hâliyle çizer."""
        if not self.ses.kelimeler:
            return []

        bosluk = yazi.getlength(" ")
        cikti: list[AltyaziBolumu] = []

        for bolum in bolumle(self.ses.kelimeler):
            satirlar = satirlara_bol(bolum, yazi.getlength, YAZI_GENISLIGI)
            kelimeler: list[AltyaziKelime] = []

            for satir_no, satir in enumerate(satirlar):
                metin = " ".join(bolum.kelimeler[i][0] for i in satir)
                x = (YAZI_GENISLIGI - yazi.getlength(metin)) / 2
                for i in satir:
                    kelime, k_bas, k_bit = bolum.kelimeler[i]
                    kelimeler.append(
                        AltyaziKelime(
                            sade=_yazi_sprite(kelime, yazi, METIN),
                            vurgu=_yazi_sprite(kelime, yazi, NEON_CAM, NEON_CAM, 0.85),
                            x=int(x) - PARILTI_PAYI,
                            y=satir_no * SATIR_ARALIGI - PARILTI_PAYI,
                            bas=k_bas,
                            bit=k_bit,
                        )
                    )
                    x += yazi.getlength(kelime) + bosluk

            cikti.append(
                AltyaziBolumu(
                    kelimeler=kelimeler,
                    yukseklik=SATIR_ARALIGI * len(satirlar),
                    bas=bolum.bas,
                    bit=bolum.bit,
                    yazi="\n".join(
                        " ".join(bolum.kelimeler[i][0] for i in satir) for satir in satirlar
                    ),
                )
            )

        # Öbek, bir sonraki başlayana kadar ekranda kalıyor: aradaki
        # sessizlikte altyazının kaybolması, videoyu boş gösteriyor.
        for i in range(len(cikti) - 1):
            cikti[i].bit = cikti[i + 1].bas
        return cikti

    def aktif_bolum(self, yerel: float) -> AltyaziBolumu | None:
        if not self.bolumler:
            return None
        secili = self.bolumler[0]
        for bolum in self.bolumler:
            if yerel >= bolum.bas - 0.05:
                secili = bolum
        return secili


class Sahneleyici:
    """Gönderinin tamamını kare kare üretir."""

    def __init__(self, sahneler: list[Sahne], sesler: list[Seslendirme]):
        if len(sahneler) != len(sesler):
            raise ValueError("Sahne ve ses sayısı eşleşmiyor.")

        self.sahneler = sahneler
        self.arkaplan = Arkaplan()
        self.gorsel = SahneGorseli(_font(148), _font(38))

        yazi = _font(ALTYAZI_PUNTO)
        self.gorunumler = [SahneGorunumu(s, ses, yazi) for s, ses in zip(sahneler, sesler)]

        self.baslangiclar: list[float] = []
        t = 0.0
        for ses in sesler:
            self.baslangiclar.append(t)
            t += ses.sure + BOSLUK_SN
        self.toplam = t - BOSLUK_SN + KUYRUK_SN

        self.marka = _yazi_sprite(
            "ASTROVA", _font(34), karistir(METIN, NEON_MOR, 0.45), NEON_MOR, 0.6
        )
        self.adres = _yazi_sprite("astro-va.com", _font(30), ALTIN, ALTIN, 0.35)

        # Altyazının arkasındaki karartma: sahne görseli parlak olduğunda
        # beyaz yazı onun üstünde eriyor. Bir kez üretiliyor.
        self.altyazi_perdesi = self._perde()

    @staticmethod
    def _perde() -> Image.Image:
        """Alt şeridi yumuşakça karartan örtü."""
        yukseklik = 520
        perde = Image.new("RGBA", (GENISLIK, yukseklik), (4, 3, 14, 0))
        maske = Image.new("L", (1, yukseklik))
        pikseller = maske.load()
        for y in range(yukseklik):
            v = y / (yukseklik - 1)
            # Üstte sıfır, ortada en koyu, altta biraz açılıyor: keskin bir
            # kenar, ekrana yapıştırılmış bir kutu gibi duruyor.
            pikseller[0, y] = int(min(1.0, yumusak_gecis(min(1.0, v * 1.7))) * 150)
        perde.putalpha(maske.resize((GENISLIK, yukseklik)))
        return perde

    def _sahne_bul(self, t: float) -> tuple[int, float]:
        sira = 0
        for i, bas in enumerate(self.baslangiclar):
            if t >= bas:
                sira = i
        return sira, t - self.baslangiclar[sira]

    def kare(self, t: float) -> Image.Image:
        sira, yerel = self._sahne_bul(t)
        gorunum = self.gorunumler[sira]
        sahne = gorunum.sahne

        tuval = self.arkaplan.kare(t)
        self.gorsel.ciz(tuval, sahne, yerel, t)

        cizim = ImageDraw.Draw(tuval)
        self._ust_serit(tuval, cizim, t)

        giris = yumusat(yerel / GIRIS_SN)

        if gorunum.rozet:
            # Rozet sahne görselinin üstünde, ortalanmış. Sola dayalı bir
            # rozet, ortalanmış bir görselle aynı karede dengesiz duruyor.
            y = 292 + int((1 - giris) * 26)
            alfa_yapistir(
                tuval,
                gorunum.rozet,
                ((GENISLIK - gorunum.rozet.width) // 2, y),
                giris,
            )

        tuval.paste(
            self.altyazi_perdesi,
            (0, YUKSEKLIK - self.altyazi_perdesi.height),
            self.altyazi_perdesi,
        )
        self._altyazi(tuval, gorunum, yerel, giris)
        return tuval

    def _ust_serit(self, tuval: Image.Image, cizim: ImageDraw.ImageDraw, t: float) -> None:
        """İlerleme çubuğu, marka ve adres.

        Çubuk "daha ne kadar var" sorusunun cevabı; cevabı göremeyen izleyici
        kaydırıyor. Adres her karede duruyor: videoyu sessiz izleyip beğenen
        biri nereye gideceğini altyazıyı beklemeden görüyor.
        """
        y = 64
        sol, sag = KENAR, GENISLIK - KENAR
        cizim.rounded_rectangle(
            [(sol, y), (sag, y + 7)], radius=4, fill=karistir(ARKA, NEON_MOR, 0.26)
        )
        dolu = max(sol + 10, sol + int((sag - sol) * min(1.0, t / self.toplam)))
        adim = 24
        for i in range(adim):
            a = sol + (dolu - sol) * i / adim
            b = sol + (dolu - sol) * (i + 1) / adim + 1
            cizim.rectangle([(a, y), (b, y + 7)], fill=karistir(NEON_MOR, NEON_CAM, i / adim))

        alfa_yapistir(tuval, self.marka, (KENAR - PARILTI_PAYI, 108 - PARILTI_PAYI))
        alfa_yapistir(
            tuval,
            self.adres,
            (GENISLIK - KENAR - self.adres.width + PARILTI_PAYI, 114 - PARILTI_PAYI),
            0.85,
        )

    def _altyazi(
        self, tuval: Image.Image, gorunum: SahneGorunumu, yerel: float, giris: float
    ) -> None:
        bolum = gorunum.aktif_bolum(yerel)
        if not bolum:
            return

        # Blok alt kenardan yukarı doğru büyüyor: iki satırlık bir öbek bir
        # satırlığın üstüne çıkıyor, altı sabit kalıyor. Alt kenarın sabit
        # olması, öbek değiştikçe yazının zıplamasını engelliyor.
        ust = ALTYAZI_TABAN - bolum.yukseklik
        obek_giris = yumusat((yerel - bolum.bas) / OBEK_GIRIS_SN)
        kaydir = int((1 - obek_giris) * 18)
        taban_alfa = giris * (0.2 + 0.8 * obek_giris)

        for kelime in bolum.kelimeler:
            vurgu = self._vurgu_orani(kelime, yerel)
            konum = (KENAR + kelime.x, ust + kelime.y + kaydir)
            alfa_yapistir(tuval, kelime.sade, konum, taban_alfa)
            if vurgu > 0.02:
                alfa_yapistir(tuval, kelime.vurgu, konum, taban_alfa * vurgu)

    @staticmethod
    def _vurgu_orani(kelime: AltyaziKelime, yerel: float) -> float:
        """Kelimenin o andaki vurgu şiddeti (0 beyaz, 1 tam neon)."""
        if yerel < kelime.bas:
            return yumusak_gecis((yerel - (kelime.bas - VURGU_GIRIS)) / VURGU_GIRIS)
        if yerel <= kelime.bit:
            return 1.0
        return 1.0 - yumusak_gecis((yerel - kelime.bit) / VURGU_CIKIS)

    def kareler(self):
        """Videonun bütün kareleri, sırayla."""
        for n in range(int(self.toplam * KARE_HIZI)):
            yield self.kare(n / KARE_HIZI)


def kapak_karesi(sahneleyici: Sahneleyici) -> Image.Image:
    """Reels kapağı: akışta ilk görünen kare, tıklamayı bu belirliyor.

    Kanca sahnesinin ortasından alınıyor: sıfırıncı saniyede sahne görseli
    henüz açılmamış oluyor ve kapak boş çıkıyor. Kancanın ortası hem sembolü
    hem ilk cümleyi gösteriyor.
    """
    ilk = sahneleyici.gorunumler[0]
    an = 1.4
    if ilk.bolumler:
        birinci = ilk.bolumler[0]
        an = min(birinci.bit - 0.15, birinci.bas + 0.9)
    return sahneleyici.kare(max(0.7, min(an, sahneleyici.toplam / 2)))


def altyazi_srt(sahneleyici: Sahneleyici) -> str:
    """Altyazıları SRT olarak verir.

    Videoya gömülü altyazı zaten var; bu dosya başka iş için: paylaşımı elle
    yapmak gerektiğinde, videoyu başka bir yere koyarken ya da metni tekrar
    kullanırken zamanlamasıyla hazır duruyor. Ayrıca denetim için okunabilir
    bir kayıt — senkronun kaydığı tek yer bile burada gözle görülüyor.
    """

    def damga(saniye: float) -> str:
        saniye = max(0.0, saniye)
        saat, kalan = divmod(saniye, 3600)
        dakika, sn = divmod(kalan, 60)
        return f"{int(saat):02d}:{int(dakika):02d}:{int(sn):02d},{int((sn % 1) * 1000):03d}"

    satirlar: list[str] = []
    sira = 1
    for i, gorunum in enumerate(sahneleyici.gorunumler):
        kaydirma = sahneleyici.baslangiclar[i]
        for bolum in gorunum.bolumler:
            satirlar.append(str(sira))
            satirlar.append(
                f"{damga(kaydirma + bolum.bas)} --> {damga(kaydirma + bolum.bit)}"
            )
            satirlar.append(bolum.yazi)
            satirlar.append("")
            sira += 1
    return "\n".join(satirlar)
