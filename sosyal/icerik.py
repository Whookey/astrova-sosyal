"""Günün gönderisi: hangi format, hangi hook, hangi cümleler, hangi etiketler.

Yorumların kendisi astro-va.com'dan geliyor. Burada yeniden yazılsaydı iki ayrı
astroloji sitesi olurdu ve paylaşımı görüp gelen kişi sitede başka bir şey
bulurdu — sosyal medyadan gelen trafiğin geri gelmemesinin en sık sebebi bu.

Bu dosyanın işi o yorumları izlenecek bir videoya dönüştürmek. Üç kural
belirliyor:

  1. **İlk cümle bir iddia ya da soru olmak zorunda.** Reels'te karar ilk bir
     buçuk saniyede veriliyor ve "12 Ekim, on iki burç için bugün" diye
     başlayan bir video o kararı kaybediyor. Hook, izleyiciye kendisiyle
     ilgili bir şey söylemeli: "üç burç için zor bir gün — seninki var mı?"
  2. **Video kısa.** Tamamlanma oranı Reels'in en ağır sinyali; otuz saniyede
     biten bir video, kırk beş saniyede bitenden çok daha fazla kişiye
     gösteriliyor. Bu yüzden sahne sayısı ve cümle uzunluğu sıkı tutuluyor.
  3. **Son sahne yorum ister.** Yorum, beğeniden de kaydetmeden de ağır bir
     sinyal ve astrolojide cevabı herkeste hazır: burcun ne.
"""
from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass, field

from .ayar import Ayarlar


@dataclass
class Sahne:
    """Bir sahne: seslendirilen cümle, üstteki rozet ve varsa büyük başlık.

    Ekrandaki akan yazı `konusma`nın kendisi — altyazı sesle birlikte kelime
    kelime vurgulanıyor. Ayrı bir "ekran metni" tutulmuyor: ikisi ayrı
    olduğunda izleyici hangisini takip edeceğini bilemiyor.
    """

    konusma: str
    baslik: str = ""
    buyuk: str = ""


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


# Etiketler: az ve konu odaklı.
#
# Otuz etiketli gönderi 2019'da işe yarıyordu; bugün Instagram konuyu metinden
# çıkarıyor ve etiket yığını erişimi artırmıyor, spam sinyali veriyor. Beş-yedi
# etiket, biri geniş biri dar olacak şekilde.
#
# #keşfet Türkiye'de hâlâ yaygın kullanılıyor ve zararı yok; tek başına erişim
# getirmiyor ama Türkçe içerik havuzuna işaret ediyor.
ORTAK_ETIKETLER = ["astroloji", "burçlar", "keşfet"]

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

# Yorum isteyen kapanış. Videonun son iki saniyesi bunun için ayrılıyor:
# izleyici zaten "benim burcum ne diyor" diye düşünüyor ve o düşünceyi yoruma
# çevirmek tek bir soru cümlesi.
YORUM_SORUSU = "Senin burcun ne? Yoruma yaz, bakalım."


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

    Yarım kalan bir cümle ("…iş bölümü…") gönderiyi ucuz gösteriyor ve
    izleyici cümleyi tamamlamak için siteye gitmiyor, kaydırıyor. Sınıra en
    yakın cümle sonu aranıyor; tam cümle uğruna sınırın %15 üstüne çıkmaya
    izin var. Hiç cümle sonu yoksa son çare kelimeden kesmek.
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

    if en_iyi > sinir * 0.25:
        return metin[: en_iyi + 1]

    kesik = metin[:sinir]
    bosluk = kesik.rfind(" ")
    return (kesik[:bosluk] if bosluk > 0 else kesik).rstrip(",;:") + "…"


def _aciklama(hook: str, govde: str, cagri: str) -> str:
    """Instagram açıklaması: ilk satır akışta görünen tek satır.

    Instagram artık açıklama metnini de aramada tarıyor, yani buraya yazılan
    Türkçe kelimeler etiketler kadar iş görüyor. Yapı sabit: hook, gövde,
    yorum sorusu, çağrı.
    """
    return f"{hook}\n\n{govde}\n\n{YORUM_SORUSU}\n\n{cagri}"


# ── Formatlar ───────────────────────────────────────────────


def _gunun_burclari(veri: dict) -> Gonderi:
    """Günün yorumları — en çok kaydedilen format.

    Kişi kendi burcunu arıyor, videoyu geri sarıyor ve kaydediyor. Kaydetme
    Reels'te en ağır sinyallerden biri; dört burç gösterip kalanı siteye
    bırakmak hem videoyu kısa tutuyor hem tıklama sebebi veriyor.
    """
    burclar = veri["signs"][:4]
    adlar = ", ".join(b["nameTr"] for b in burclar)

    sahneler = [
        Sahne(
            konusma="Bugün dört burcun günü tamamen değişiyor. Seninki var mı?",
            baslik="BUGÜN",
            buyuk="Seninki var mı?",
        )
    ]

    for burc in burclar:
        cumle = _kirp(burc["advice"] or burc["summary"], 105)
        sahneler.append(Sahne(konusma=f"{burc['nameTr']}. {cumle}", baslik=burc["nameTr"].upper()))

    sahneler.append(
        Sahne(
            konusma=(
                "Kalan sekiz burç ve kendi doğum haritan profildeki linkte. Ücretsiz. "
                + YORUM_SORUSU
            ),
            baslik="DEVAMI",
            buyuk="Link profilde",
        )
    )

    return Gonderi(
        format="gunun_burclari",
        tarih=veri["date"],
        sahneler=sahneler,
        aciklama=_aciklama(
            "Bugün dört burcun günü tamamen değişiyor. Seninki var mı?",
            f"Videoda {adlar} var. Kalan sekiz burcun yorumu ve kendi doğum haritan "
            "profildeki linkte — üyelik yok, ücretsiz.\n\n"
            "Doğum haritan güneş burcundan çok daha fazlasını söyler: Ay'ın, "
            "Merkür'ün ve yükselenin bambaşka burçlarda olabilir.",
            "🔮 astro-va.com — ücretsiz doğum haritası",
        ),
        etiketler=ORTAK_ETIKETLER + ["günlükburç", "burçyorumları", "astrolojitürkiye"],
        hedef=veri["links"]["daily"],
    )


def _burc_uyumu(veri: dict) -> Gonderi:
    """Uyum — en çok aranan konu, en yüksek satın alma niyeti."""
    cift = veri["pair"]
    a, b = cift["aNameTr"], cift["bNameTr"]

    sahneler = [
        Sahne(
            konusma=f"{a} ve {b} uyumlu mu? Herkesin verdiği cevap yanlış.",
            baslik="UYUM",
            buyuk=f"{a} + {b}",
        ),
        Sahne(
            konusma=f"Tablolar {cift['score']} diyor. Ama o puan sadece iki güneş burcuna bakıyor.",
            baslik=f"{cift['score']}/100",
        ),
        Sahne(konusma=_kirp(cift["summary"], 130), baslik="ÖZET"),
    ]

    for bolum in cift["sections"][:1]:
        sahneler.append(Sahne(konusma=_kirp(bolum["body"], 125), baslik=bolum["heading"].upper()))

    sahneler.append(
        Sahne(
            konusma=(
                "Gerçek uyum iki doğum haritasının karşılaştırmasında. "
                "İkinizin tarihini gir, ücretsiz gör. " + YORUM_SORUSU
            ),
            baslik="ASIL CEVAP",
            buyuk="İki harita, iki insan",
        )
    )

    return Gonderi(
        format="burc_uyumu",
        tarih=veri["date"],
        sahneler=sahneler,
        aciklama=_aciklama(
            f"{a} ve {b} uyumlu mu? Herkesin verdiği cevap yanlış.",
            f"Uyum tabloları {cift['score']}/100 diyor ama o puan sadece iki güneş "
            "burcuna bakıyor: 144 ihtimalden biri.\n\n"
            "Gerçek uyum iki doğum haritasının karşılaştırılmasında çıkıyor — Ay, "
            "Venüs ve Mars ikinizde de bambaşka burçlarda olabilir. İkinizin doğum "
            "tarihini gir, aranızdaki gezegen açılarını ve uyum puanını ücretsiz gör.",
            "💜 astro-va.com — ücretsiz burç uyumu hesaplama",
        ),
        etiketler=ORTAK_ETIKETLER
        + ["burçuyumu", "sinastri", BURC_ETIKETI.get(a, "burçlar"), BURC_ETIKETI.get(b, "burçlar")],
        hedef=veri["links"]["synastry"],
    )


def _yukselen(veri: dict) -> Gonderi:
    """Yükselen: hem en çok aranan hem satın alma niyetine en yakın konu."""
    sahneler = [
        Sahne(
            konusma="Güneş burcun sana hiç uymuyorsa, sorun sende değil.",
            baslik="YÜKSELEN",
            buyuk="Sorun sende değil",
        ),
        Sahne(
            konusma=(
                "Güneş burcun doğum tarihinden çıkıyor. Yükselenin doğum saatinden, "
                "ve her iki saatte bir değişiyor."
            ),
            baslik="FARK",
        ),
        Sahne(
            konusma=(
                "Yükselen, insanların seni ilk gördüğünde ne gördüğü. "
                "Aynı gün doğan iki kişi dışarıdan bambaşka görünebilir."
            ),
            baslik="NE ANLATIR",
        ),
        Sahne(
            konusma="Doğum saatinin dört dakika şaşması yükseleni bir derece kaydırıyor.",
            baslik="DİKKAT",
            buyuk="4 dakika = 1 derece",
        ),
        Sahne(
            konusma=(
                "Yükselenini otuz saniyede ücretsiz hesapla, link profilde. " + YORUM_SORUSU
            ),
            baslik="HESAPLA",
            buyuk="Link profilde",
        ),
    ]

    return Gonderi(
        format="yukselen",
        tarih=veri["date"],
        sahneler=sahneler,
        aciklama=_aciklama(
            "Güneş burcun sana hiç uymuyorsa, sorun sende değil.",
            "Güneş burcu doğum tarihinden çıkar; yükselen doğum saatinden ve her iki "
            "saatte bir değişir. Aynı gün doğan iki kişi dışarıdan bambaşka görünebilir.\n\n"
            "Yükselen, insanların seni ilk gördüğünde gördüğü şey — haritanın da "
            "başlangıç noktası. Doğum saatinin dört dakika şaşması yükseleni bir derece "
            "kaydırır, o yüzden kimlikteki saati kullan.",
            "⬆️ astro-va.com — ücretsiz yükselen burç hesaplama",
        ),
        etiketler=ORTAK_ETIKETLER + ["yükselenburç", "yükselenburçhesaplama", "doğumharitası"],
        hedef=veri["links"]["rising"],
    )


def _tek_burc(veri: dict) -> Gonderi:
    odak = veri["focus"]
    burc = next(b for b in veri["signs"] if b["sign"] == odak["sign"])
    ad = burc["nameTr"]

    sahneler = [
        Sahne(
            konusma=f"{ad} burcuysan bugünü kaydet. Sebebini birazdan anlayacaksın.",
            baslik=ad.upper(),
            buyuk=f"{ad} burçları",
        ),
        Sahne(konusma=_kirp(burc["summary"], 140), baslik="BUGÜN"),
        Sahne(konusma=_kirp(burc["advice"], 120), baslik="ÖNERİ"),
        Sahne(
            konusma=(
                f"Ama bu yorum {ad} burcunda doğan herkes için aynı. Doğum haritan sadece senin."
            ),
            baslik="AMA",
            buyuk="Bu yorum herkese aynı",
        ),
        Sahne(
            konusma="Kendi haritanı ücretsiz hesapla, link profilde. " + YORUM_SORUSU,
            baslik="SENİN HARİTAN",
            buyuk="Link profilde",
        ),
    ]

    return Gonderi(
        format="tek_burc",
        tarih=veri["date"],
        sahneler=sahneler,
        aciklama=_aciklama(
            f"{ad} burcuysan bugünü kaydet.",
            f"{_kirp(burc['summary'], 220)}\n\n"
            f"Bu yorum {ad} burcunda doğan herkes için geçerli. Doğum haritan ise "
            "sadece senin: Ay'ın, Merkür'ün ve yükselenin bambaşka burçlarda olabilir.",
            "✨ astro-va.com — ücretsiz doğum haritası",
        ),
        etiketler=ORTAK_ETIKETLER + [BURC_ETIKETI.get(ad, "burçlar"), "günlükburç", "burçyorumu"],
        hedef=burc["url"],
    )


def _dogum_haritasi(veri: dict) -> Gonderi:
    sahneler = [
        Sahne(
            konusma="Güneş burcun, doğum haritanın sadece onda biri. Gerisini kimse söylemiyor.",
            baslik="DOĞUM HARİTASI",
            buyuk="10 gezegen, 1 tanesi",
        ),
        Sahne(
            konusma=(
                "Ay burcun neye ihtiyaç duyduğunu, Merkür nasıl anlattığını, "
                "Venüs nasıl sevdiğini, Mars neye kızdığını gösteriyor."
            ),
            baslik="NE GÖSTERİR",
        ),
        Sahne(
            konusma=(
                "Bir de evler var. Burç nasıl davrandığını söylüyor, ev hayatının neresinde."
            ),
            baslik="EVLER",
            buyuk="Burç: nasıl · Ev: nerede",
        ),
        Sahne(
            konusma=(
                "Hepsi ücretsiz hesaplanıyor. Üyelik yok, kesilmiş bölüm yok. "
                "Tarihin, saatin ve şehrin yeterli."
            ),
            baslik="ÜCRETSİZ",
        ),
        Sahne(
            konusma="Link profilde. " + YORUM_SORUSU,
            baslik="HESAPLA",
            buyuk="Link profilde",
        ),
    ]

    return Gonderi(
        format="dogum_haritasi",
        tarih=veri["date"],
        sahneler=sahneler,
        aciklama=_aciklama(
            "Güneş burcun, doğum haritanın sadece onda biri.",
            "Ay burcun neye ihtiyaç duyduğunu, Merkür nasıl anlattığını, Venüs nasıl "
            "sevdiğini, Mars neye kızdığını gösterir. Bir de evler var: burç nasıl "
            "davrandığını, ev hayatının neresinde davrandığını söyler.\n\n"
            "Hepsi ücretsiz hesaplanıyor — üyelik yok, kesilmiş bölüm yok. Doğum "
            "tarihin, saatin ve şehrin yeterli.",
            "🌙 astro-va.com — ücretsiz doğum haritası",
        ),
        etiketler=ORTAK_ETIKETLER
        + ["doğumharitası", "doğumharitasıhesaplama", "astrolojihesaplama"],
        hedef=veri["links"]["natal"],
    )


URETICILER = {
    "gunun_burclari": _gunun_burclari,
    "burc_uyumu": _burc_uyumu,
    "yukselen": _yukselen,
    "tek_burc": _tek_burc,
    "dogum_haritasi": _dogum_haritasi,
}

# Günde birden fazla paylaşım yapılırken ikinci gönderi bu sıradan kaydırılarak
# seçiliyor: aynı gün iki kez aynı formatı paylaşmak hem sıkıcı hem de
# Instagram tarafında tekrar sinyali.
SIRA = ["gunun_burclari", "burc_uyumu", "yukselen", "tek_burc", "dogum_haritasi"]


def gunun_gonderisi(
    veri: dict, format_zorla: str | None = None, kaydir: int = 0
) -> Gonderi:
    """Günün formatını siteden okur; istenirse zorlanır ya da sırada kaydırılır."""
    secim = format_zorla or veri.get("format") or "gunun_burclari"
    if not format_zorla and kaydir:
        yer = SIRA.index(secim) if secim in SIRA else 0
        secim = SIRA[(yer + kaydir) % len(SIRA)]
    return URETICILER.get(secim, _gunun_burclari)(veri)
