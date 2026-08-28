"""Günün gönderisi: hangi format, hangi metin, hangi altyazı, hangi başlık.

Metnin tamamı astro-va.com'dan geliyor. Burada yeniden yazılsaydı iki ayrı
astroloji sitesi olurdu ve paylaşımı görüp gelen kişi sitede başka bir şey
bulurdu — sosyal medyadan gelen trafiğin geri gelmemesinin en sık sebebi bu.

Bu dosyanın işi yorum üretmek değil, siteden gelen cümleleri konuşulabilir
sahnelere bölmek ve her sahnenin ekranda ne yazacağını söylemek.
"""
from __future__ import annotations

import json
import textwrap
import urllib.request
from dataclasses import dataclass, field

from .ayar import Ayarlar


@dataclass
class Sahne:
    """Bir sahne: seslendirilen cümle ve ekranda duran satırlar."""

    konusma: str
    baslik: str = ""
    satirlar: list[str] = field(default_factory=list)
    vurgu: str = ""


@dataclass
class Gonderi:
    format: str
    tarih: str
    sahneler: list[Sahne]
    aciklama: str
    etiketler: list[str]
    hedef: str

    @property
    def anlatim(self) -> str:
        return " ".join(sahne.konusma for sahne in self.sahneler)


# Etiketler bilerek kısa ve konu odaklı. Otuz etiketli bir gönderi 2019'da
# işe yarıyordu; bugün Instagram konuyu metinden çıkarıyor ve etiket yığını
# erişimi artırmıyor, spam sinyali veriyor.
ORTAK_ETIKETLER = ["astroloji", "burçlar", "doğumharitası", "astrovacom"]

BURC_ETIKETI = {
    "Koç": "koçburcu",
    "Boğa": "boğaburcu",
    "İkizler": "ikizlerburcu",
    "Yengeç": "yengeçburcu",
    "Aslan": "aslanburcu",
    "Başak": "başakburcu",
    "Terazi": "teraziburcu",
    "Akrep": "akrepburcu",
    "Yay": "yayburcu",
    "Oğlak": "oğlakburcu",
    "Kova": "kovaburcu",
    "Balık": "balıkburcu",
}


def gunun_verisi(ayarlar: Ayarlar, gun: str | None = None) -> dict:
    """Siteden günün içeriğini çeker."""
    adres = f"{ayarlar.site}/api/social/today"
    if gun:
        adres += f"?gun={gun}"
    istek = urllib.request.Request(adres, headers={"User-Agent": "astrova-sosyal/1"})
    with urllib.request.urlopen(istek, timeout=30) as cevap:
        govde = json.loads(cevap.read().decode("utf-8"))
    if not govde.get("success"):
        raise RuntimeError(f"Site içerik vermedi: {govde}")
    return govde["data"]


def _kirp(metin: str, sinir: int) -> str:
    """Cümle sınırından kısaltır.

    Ekranda yarım kalan bir cümle ("…iş bölümü…") gönderiyi ucuz gösteriyor ve
    izleyici cümleyi tamamlamak için siteye gitmiyor, kaydırıyor. Bu yüzden
    sınıra en yakın cümle sonu aranıyor ve tam cümle uğruna sınırın %15
    üstüne çıkmaya izin veriliyor. Hiç cümle sonu yoksa son çare kelimeden
    kesmek — ama bu artık istisna.
    """
    metin = " ".join(metin.split())
    if len(metin) <= sinir:
        return metin

    tavan = int(sinir * 1.15)
    en_iyi = -1
    for isaret in (". ", "! ", "? "):
        yer = 0
        while True:
            yer = metin.find(isaret, yer)
            if yer < 0 or yer > tavan:
                break
            en_iyi = max(en_iyi, yer)
            yer += 1

    # Çok kısa bir ilk cümle uğruna geri kalanı atmak da doğru değil: sınırın
    # dörtte birinden kısaysa kelimeden kesmek daha çok şey söylüyor.
    if en_iyi > sinir * 0.25:
        return metin[: en_iyi + 1]

    kesik = metin[:sinir]
    bosluk = kesik.rfind(" ")
    return (kesik[:bosluk] if bosluk > 0 else kesik).rstrip(",;:") + "…"


def _satirla(metin: str, genislik: int = 24) -> list[str]:
    return textwrap.wrap(metin, width=genislik)


def _gunun_burclari(veri: dict) -> Gonderi:
    """On iki burcun bugünü, hızlı geçen bir liste.

    En çok kaydedilen format bu: kişi kendi burcunu arıyor, videoyu geri
    sarıyor ve kaydediyor. Kaydetme Reels'te en ağır sinyallerden biri.
    """
    sahneler = [
        Sahne(
            konusma=f"{veri['dateTr']}, on iki burç için bugün.",
            baslik="BUGÜN",
            satirlar=_satirla(veri["dateTr"], 18),
            vurgu="12 burç",
        )
    ]

    # Altı burç, on iki değil. Otuz saniyeye on iki cümle sığmıyor ve
    # hızlandırılmış anlatım anlaşılmıyor; kalan altısı için açıklama
    # siteye yolluyor. Reels'te tamamlanma oranı en ağır sinyal.
    for burc in veri["signs"][:6]:
        cumle = _kirp(burc["advice"] or burc["summary"], 125)
        sahneler.append(
            Sahne(
                konusma=f"{burc['nameTr']}. {cumle}",
                baslik=burc["nameTr"].upper(),
                satirlar=_satirla(cumle, 24),
                vurgu=f"şanslı sayı {burc['luckyNumber']}",
            )
        )

    sahneler.append(
        Sahne(
            konusma="Kendi burcunun tamamı ve doğum haritan astro-va nokta com'da. Ücretsiz.",
            baslik="DEVAMI",
            satirlar=["astro-va.com", "ücretsiz doğum haritası"],
            vurgu="link profilde",
        )
    )

    burclar = ", ".join(b["nameTr"] for b in veri["signs"][:6])
    aciklama = (
        f"{veri['dateTr']} — günün burç yorumları.\n\n"
        f"Videoda: {burclar}. On iki burcun tamamı ve kendi doğum haritan "
        f"profildeki linkte, ücretsiz.\n\n"
        "Doğum haritan güneş burcundan çok daha fazlasını söyler: Ay'ın, "
        "Merkür'ün ve yükselenin bambaşka burçlarda olabilir."
    )
    return Gonderi(
        format="gunun_burclari",
        tarih=veri["date"],
        sahneler=sahneler,
        aciklama=aciklama,
        etiketler=ORTAK_ETIKETLER + ["günlükburç", "burçyorumları"],
        hedef=veri["links"]["daily"],
    )


def _burc_uyumu(veri: dict) -> Gonderi:
    cift = veri["pair"]
    a, b = cift["aNameTr"], cift["bNameTr"]

    sahneler = [
        Sahne(
            konusma=f"{a} ve {b}. Gerçekte ne oluyor?",
            baslik="UYUM",
            satirlar=[f"{a} + {b}"],
            vurgu=f"{cift['score']}/100",
        ),
        Sahne(
            konusma=_kirp(cift["summary"], 165),
            baslik="ÖZET",
            satirlar=_satirla(_kirp(cift["summary"], 165), 24),
        ),
    ]

    for bolum in cift["sections"][:2]:
        cumle = _kirp(bolum["body"], 155)
        sahneler.append(
            Sahne(
                konusma=cumle,
                baslik=bolum["heading"].upper(),
                satirlar=_satirla(cumle, 24),
            )
        )

    sahneler.append(
        Sahne(
            konusma=(
                "Ama bu iki güneş burcu. Gerçek uyum iki doğum haritasının "
                "karşılaştırmasında. Onu da ücretsiz hesaplayabilirsin."
            ),
            baslik="ASIL SORU",
            satirlar=["İki güneş burcu değil,", "iki doğum haritası"],
            vurgu="astro-va.com",
        )
    )

    aciklama = (
        f"{a} + {b} uyumu — {cift['score']}/100.\n\n"
        "Ama bu iki güneş burcunun karşılaştırması: 144 ihtimalden biri. "
        "Gerçek uyum iki doğum haritasının karşılaştırılmasında çıkıyor — "
        "Ay, Venüs ve Mars ikinizde de bambaşka burçlarda olabilir.\n\n"
        "İkinizin doğum tarihini gir, aranızdaki gezegen açılarını ve uyum "
        "puanını ücretsiz gör. Link profilde."
    )
    return Gonderi(
        format="burc_uyumu",
        tarih=veri["date"],
        sahneler=sahneler,
        aciklama=aciklama,
        etiketler=ORTAK_ETIKETLER
        + ["burçuyumu", "sinastri", BURC_ETIKETI.get(a, "burçlar"), BURC_ETIKETI.get(b, "burçlar")],
        hedef=veri["links"]["synastry"],
    )


def _yukselen(veri: dict) -> Gonderi:
    """Yükselen burç: hem en çok aranan hem satın alma niyetine en yakın konu."""
    sahneler = [
        Sahne(
            konusma="Güneş burcun seni anlatmıyorsa sebebi bu olabilir.",
            baslik="YÜKSELEN",
            satirlar=["Güneş burcun", "seni anlatmıyor mu?"],
            vurgu="cevabı yükselende",
        ),
        Sahne(
            konusma=(
                "Güneş burcun doğum tarihinden çıkar. Yükselenin ise doğum "
                "saatinden — ve her iki saatte bir değişir."
            ),
            baslik="FARK",
            satirlar=["Güneş: doğum tarihi", "Yükselen: doğum saati"],
            vurgu="2 saatte bir değişir",
        ),
        Sahne(
            konusma=(
                "Yükselen, insanların seni ilk gördüğünde ne gördüğü. "
                "Aynı gün doğan iki kişinin yükseleni farklıysa dışarıdan "
                "bambaşka görünürler."
            ),
            baslik="NE ANLATIR",
            satirlar=["İlk izlenim", "Dış görünüş", "Haritanın başlangıcı"],
        ),
        Sahne(
            konusma=(
                "Doğum saatinin dört dakika şaşması yükseleni bir derece "
                "kaydırır. Nüfus cüzdanındaki saati kullan."
            ),
            baslik="DİKKAT",
            satirlar=["4 dakika = 1 derece"],
            vurgu="kimlikteki saat",
        ),
        Sahne(
            konusma="Yükselenini otuz saniyede ücretsiz hesapla. Link profilde.",
            baslik="HESAPLA",
            satirlar=["astro-va.com", "yükselen burç hesaplama"],
            vurgu="ücretsiz",
        ),
    ]

    aciklama = (
        "Güneş burcun seni anlatmıyorsa sebebi yükselenin olabilir.\n\n"
        "Güneş burcu doğum tarihinden çıkar; yükselen doğum saatinden ve her "
        "iki saatte bir değişir. Aynı gün doğan iki kişi dışarıdan bambaşka "
        "görünebilir.\n\n"
        "Yükselenini ücretsiz hesapla — kayıt yok, sonuç aynı anda ekranda. "
        "Link profilde."
    )
    return Gonderi(
        format="yukselen",
        tarih=veri["date"],
        sahneler=sahneler,
        aciklama=aciklama,
        etiketler=ORTAK_ETIKETLER + ["yükselenburç", "yükselenburçhesaplama"],
        hedef=veri["links"]["rising"],
    )


def _tek_burc(veri: dict) -> Gonderi:
    odak = veri["focus"]
    burc = next(b for b in veri["signs"] if b["sign"] == odak["sign"])

    ozet = _kirp(burc["summary"], 180)
    ogut = _kirp(burc["advice"], 150)

    sahneler = [
        Sahne(
            konusma=f"{burc['nameTr']} burcu, bugün.",
            baslik=burc["nameTr"].upper(),
            satirlar=[veri["dateTr"]],
            vurgu=burc["element"],
        ),
        Sahne(konusma=ozet, baslik="BUGÜN", satirlar=_satirla(ozet, 24)),
        Sahne(konusma=ogut, baslik="ÖNERİ", satirlar=_satirla(ogut, 24)),
        Sahne(
            konusma=(
                f"Ama bu yorum {burc['nameTr']} burcunda doğan herkes için aynı. "
                "Doğum haritan sadece senin."
            ),
            baslik="AMA",
            satirlar=["Bu yorum herkes için aynı.", "Doğum haritan değil."],
            vurgu="astro-va.com",
        ),
    ]

    aciklama = (
        f"{burc['nameTr']} burcu — {veri['dateTr']}.\n\n"
        f"{ozet}\n\n"
        f"Bu yorum {burc['nameTr']} burcunda doğan herkes için geçerli. "
        "Doğum haritan ise sadece senin: Ay'ın, Merkür'ün ve yükselenin "
        "bambaşka burçlarda olabilir. Ücretsiz hesapla, link profilde."
    )
    return Gonderi(
        format="tek_burc",
        tarih=veri["date"],
        sahneler=sahneler,
        aciklama=aciklama,
        etiketler=ORTAK_ETIKETLER
        + [BURC_ETIKETI.get(burc["nameTr"], "burçlar"), "günlükburç"],
        hedef=burc["url"],
    )


def _dogum_haritasi(veri: dict) -> Gonderi:
    sahneler = [
        Sahne(
            konusma="Doğum haritanda on gezegen var. Güneş burcun sadece biri.",
            baslik="DOĞUM HARİTASI",
            satirlar=["10 gezegen.", "Güneş burcun 1 tanesi."],
            vurgu="astro-va.com",
        ),
        Sahne(
            konusma=(
                "Ay burcun neye ihtiyaç duyduğunu, Merkür nasıl anlattığını, "
                "Venüs nasıl sevdiğini, Mars neye kızdığını gösterir."
            ),
            baslik="NE GÖSTERİR",
            satirlar=["Ay: ihtiyaçların", "Merkür: anlatma biçimin",
                      "Venüs: sevme biçimin", "Mars: öfken"],
        ),
        Sahne(
            konusma=(
                "Bir de evler var: gezegenin burcu nasıl davrandığını, evi "
                "hayatının neresinde davrandığını söyler."
            ),
            baslik="EVLER",
            satirlar=["Burç: nasıl", "Ev: nerede"],
        ),
        Sahne(
            konusma=(
                "Hepsi ücretsiz hesaplanıyor. Üyelik yok, kesilmiş bölüm yok. "
                "Doğum tarihin, saatin ve şehrin yeterli."
            ),
            baslik="ÜCRETSİZ",
            satirlar=["Üyelik yok.", "Kesilmiş bölüm yok."],
            vurgu="astro-va.com",
        ),
    ]

    aciklama = (
        "Doğum haritanda on gezegen var; güneş burcun sadece bir tanesi.\n\n"
        "Ay burcun neye ihtiyaç duyduğunu, Merkür nasıl anlattığını, Venüs "
        "nasıl sevdiğini, Mars neye kızdığını gösterir. Bir de evler var: "
        "gezegenin burcu nasıl davrandığını, evi hayatının neresinde "
        "davrandığını söyler.\n\n"
        "Hepsi ücretsiz — üyelik yok, kesilmiş bölüm yok. Link profilde."
    )
    return Gonderi(
        format="dogum_haritasi",
        tarih=veri["date"],
        sahneler=sahneler,
        aciklama=aciklama,
        etiketler=ORTAK_ETIKETLER + ["doğumharitasıhesaplama", "astrolojihesaplama"],
        hedef=veri["links"]["natal"],
    )


URETICILER = {
    "gunun_burclari": _gunun_burclari,
    "burc_uyumu": _burc_uyumu,
    "yukselen": _yukselen,
    "tek_burc": _tek_burc,
    "dogum_haritasi": _dogum_haritasi,
}


def gunun_gonderisi(veri: dict, format_zorla: str | None = None) -> Gonderi:
    """Günün formatını siteden okur; istenirse elle bir format zorlanabilir."""
    secim = format_zorla or veri.get("format") or "gunun_burclari"
    uretici = URETICILER.get(secim, _gunun_burclari)
    return uretici(veri)
