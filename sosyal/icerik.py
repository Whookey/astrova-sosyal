"""Senaryo motoru: bir Reels'in ne anlatacağı, hangi sırayla ve hangi görselle.

Önceki hâl bir senaryo motoru değildi, bir cümle listesiydi: siteden gelen
metin parçalara bölünüp arka arkaya diziliyordu. Sonuç ekranda şöyle
duruyordu —

    "Başak + Aslan."
    "Herkesin verdiği cevap."
    "Yanlış."
    "Tablolar 68 diyor."

Bunlar cümle değil, cümle kırıntısı. İzleyici bağlantıyı kendisi kurmak
zorunda kalıyor ve kurmuyor: kaydırıyor. Videonun otomatik üretildiği de tam
burada belli oluyor.

Buradaki kurgu bir hikâye iskeleti:

    KANCA      merak ya da iddia — ilk üç saniye
    MERAK      neden bakmaya devam etmeli
    BİLGİ      asıl veri (siteden gelen)
    AÇIKLAMA   o verinin ne demek olduğu
    SONUÇ      izleyiciye dönen cümle
    ÇAĞRI      tek ve net bir adım

Her sahne **tam bir cümle** konuşuyor. Ekrana bölünmesi ayrı bir iş
(`altyazi.py`) ve orada da kelime kelime değil, anlam öbeği olarak
bölünüyor.

Her sahnenin bir de görseli var (`gorsel` alanı): sahne neyi anlatıyorsa onu
gösteren bir sahne kurulumu — iki burç sembolü, tek sembol, dönen çark, uyum
puanı. Bütün video boyunca aynı arka planı göstermek, videoyu "arka plan +
altyazı" hissine düşüren şeydi.

Metnin bilgisi hâlâ siteden geliyor; burada yeniden yazılan tek şey o bilgiyi
saran cümleler. Paylaşımı görüp astro-va.com'a gelen kişi orada aynı yorumu
buluyor.
"""
from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass, field, replace

from .ayar import Ayarlar
from .metin import TekrarSuzgeci, agirlik, cumlelere_bol, kucult, sadelestir

# ── Sahne modeli ────────────────────────────────────────────

# Sahne türleri. Görsel kurgu ve süre bunlara bakıyor: kanca sahnesi daha
# hızlı giriyor, çağrı sahnesi ekranda biraz daha uzun duruyor.
KANCA = "kanca"
MERAK = "merak"
BILGI = "bilgi"
ACIKLAMA = "aciklama"
SONUC = "sonuc"
CAGRI = "cagri"


@dataclass
class Sahne:
    """Bir sahne: konuşulan cümle, sahnenin işlevi ve görsel kurulumu.

    `konusma` tam ve doğal bir cümle. Ekranda nasıl bölüneceğine bu dosya
    karışmıyor — bölme, gerçek konuşma zamanlamasıyla `altyazi.py`de yapılıyor.
    """

    konusma: str
    tur: str = BILGI
    # Görsel kurulum: "ikili", "tek", "cark", "sayi", "takimyildizi", "enerji"
    gorsel: str = "cark"
    # Görselde kullanılacak burçlar (site anahtarı ya da Türkçe ad).
    burclar: tuple[str, ...] = ()
    # Üstteki küçük etiket. Boşsa çizilmiyor.
    rozet: str = ""
    # Ekranda büyük gösterilecek sayı (uyum puanı gibi).
    sayi: str = ""
    # Seslendirmede öne çıkarılacak kelimeler.
    vurgular: tuple[str, ...] = ()


@dataclass
class Gonderi:
    format: str
    tarih: str
    sahneler: list[Sahne]
    aciklama: str
    etiketler: list[str]
    hedef: str
    # Videonun konusu — geçmişle karşılaştırıp aynı şeyi iki gün üst üste
    # anlatmamak için (`hafiza.py`).
    konu: str = ""
    baslik: str = ""
    kategori: str = ""
    sahne_metinleri: list[str] = field(default_factory=list)

    @property
    def anlatim(self) -> str:
        return " ".join(sahne.konusma for sahne in self.sahneler)


# ── Sabitler ────────────────────────────────────────────────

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
    istek = urllib.request.Request(adres, headers={"User-Agent": "astrova-sosyal/2"})
    with urllib.request.urlopen(istek, timeout=30) as cevap:
        govde = json.loads(cevap.read().decode("utf-8"))
    if not govde.get("success"):
        raise RuntimeError(f"Site içerik vermedi: {govde}")
    return govde["data"]


def _gun_sayisi(tarih: str) -> int:
    """Tarihten türeyen sayı. Varyant seçimleri buna bakıyor: aynı gün her
    çalıştırmada aynı kanca, ertesi gün başkası."""
    try:
        y, a, g = (int(p) for p in tarih.split("-"))
    except ValueError:
        return 0
    return y * 372 + a * 31 + g


def _sec(secenekler: list[str], tohum: int) -> str:
    """Varyantlardan birini seçer. Her video aynı cümleyle başlamasın diye."""
    return secenekler[tohum % len(secenekler)]


def _tek_cumle(metin: str, sinir: int = 150) -> str:
    """Metnin ilk tam cümlesini, gerekiyorsa ikincisini de alır.

    Kırpma cümle sınırından yapılıyor: yarım bırakılan bir cümle hem
    seslendirmede tuhaf duruyor hem de ekranda "…" ile bitiyor ve bu, videoyu
    otomatik üretilmiş gösteren en ucuz ayrıntı.
    """
    cumleler = cumlelere_bol(metin)
    if not cumleler:
        return ""
    cikti = cumleler[0]
    for sonraki in cumleler[1:]:
        if len(cikti) + len(sonraki) + 1 > sinir:
            break
        cikti = f"{cikti} {sonraki}"
    return cikti


def _nokta(metin: str) -> str:
    """Cümleyi noktalamayla bitirir. Noktasız cümleyi seslendirme asılı
    bırakıyor, cümle sonu düşmüyor ve robot gibi duyuluyor."""
    metin = metin.strip()
    if metin and metin[-1] not in ".!?…":
        metin += "."
    return metin


# ── Çağrılar ────────────────────────────────────────────────
#
# Her videoda aynı cümleyi tekrar etmek, hesabı takip eden birinde "bot"
# izlenimi bırakıyor. Çağrılar formata göre ayrı ve kendi içinde varyantlı.
CAGRILAR = {
    "natal": [
        "Kendi doğum haritanı Astrova'da ücretsiz çıkarabilirsin.",
        "Doğum haritanı görmek istersen adres profilde: astro-va.com.",
        "Haritanın tamamını Astrova'da, üyelik olmadan görebilirsin.",
    ],
    "synastry": [
        "İkinizin doğum tarihini Astrova'ya gir, gerçek uyum puanınızı gör.",
        "Aranızdaki gezegen açılarını Astrova'da ücretsiz hesaplayabilirsin.",
        "Uyum analizinin tamamı Astrova'da; iki tarih girmen yeterli.",
    ],
    "daily": [
        "Kendi burcunun bugünkü yorumunu Astrova'da okuyabilirsin.",
        "On iki burcun bugünü Astrova'da, profildeki linkte.",
        "Bugünün tamamını görmek için Astrova'ya bakabilirsin.",
    ],
    "rising": [
        "Yükselenini Astrova'da otuz saniyede hesaplayabilirsin.",
        "Doğum saatini gir, yükselenini Astrova ücretsiz söylesin.",
    ],
}

# Yorum isteyen kapanış ayrı bir cümle olarak duruyor: çağrı ile aynı cümleye
# sıkıştırıldığında ikisi de zayıflıyor.
#
# "Listede var mıydı" yalnızca birden çok burcun sayıldığı videoda anlamlı;
# tek burcu anlatan bir videonun sonunda ortada liste olmuyor ve soru
# videoyu izlememiş gibi duruyor.
YORUM_SORULARI = [
    "Peki senin burcun ne? Yoruma yaz.",
    "Sen hangi burçsun? Yorumlara bekliyorum.",
    "Burcunu yoruma yaz, ona da bakalım.",
]
YORUM_SORULARI_LISTE = YORUM_SORULARI + ["Burcun bu listede var mıydı? Yoruma yaz."]


class Kurgu:
    """Sahneleri tekrar süzgecinden geçirerek biriktirir.

    İki tür sahne var:

      · `anlat` — bizim yazdığımız cümleler. Süzülmüyor; hikâyenin iskeleti
        onlar. Ama hafızaya alınıyor, çünkü siteden gelen bir cümlenin onları
        tekrar etmesi de tekrar.
      · `veri` — siteden gelen metin. Sırayla adaylar deneniyor; ilk tekrar
        olmayan kullanılıyor, hiçbiri kalmazsa sahne kurulmuyor.
    """

    def __init__(self) -> None:
        self.suzgec = TekrarSuzgeci()
        self.sahneler: list[Sahne] = []

    def anlat(self, konusma: str, **kwargs) -> Sahne:
        konusma = _nokta(konusma)
        self.suzgec.kaydet(konusma)
        sahne = Sahne(konusma=konusma, **kwargs)
        self.sahneler.append(sahne)
        return sahne

    def veri(self, adaylar: list[str], sinir: int = 150, **kwargs) -> bool:
        # Siteden gelen cümleler önce sadeleştiriliyor, sonra en sade olan
        # öne alınıyor. Videoyu astroloji bilen biri değil, akışta karşısına
        # çıkan herkes izliyor: "Jüpiter etkisi genişleme getiriyor" cümlesi
        # doğru ama dinleyen kişiye ne yapacağını söylemiyor ve
        # söylemediği için kaydırılıyor.
        temizler = [sadelestir(a) for a in adaylar if a]
        temizler.sort(key=agirlik)

        metin = self.suzgec.ilk_uygun(temizler)
        if not metin:
            return False
        self.sahneler.append(Sahne(konusma=_nokta(_tek_cumle(metin, sinir)), **kwargs))
        return True


# ── Görsel çeşitliliği ──────────────────────────────────────
#
# Yayınlanan ilk videolarda altı sahnenin dördü aynı görseli çiziyordu: aynı
# burç sembolü, aynı çemberde, yirmi saniye boyunca. Ses değişiyor, altyazı
# değişiyor, ekran değişmiyor. İzleyici için bu tek bir kare demek ve tek
# kareyi izlemek için kimse durmuyor.
#
# Kural sahne kurulurken tek tek uygulanamıyordu: her format kendi görselini
# seçiyor ve seçerken diğer sahneleri görmüyor. Bu yüzden düzeltme senaryo
# tamamlandıktan sonra, hepsine birden bakarak yapılıyor.

# Hangi görselin yerine ne konabilir.
#
# Sıra önemli: ilk uygun olan seçiliyor. Genel görseller (çark, takımyıldız,
# enerji) her sahnede çalışıyor; `ikili` iki burç, `tek` bir burç, `sayi` ise
# bir sayı istiyor ve olmadıkları yerde çizilecek bir şey kalmıyor.
_GORSEL_ALTERNATIF = {
    "tek": ("element", "takimyildizi", "enerji", "cark"),
    "ikili": ("element", "enerji", "takimyildizi", "cark"),
    "cark": ("takimyildizi", "element", "enerji"),
    "sayi": ("takimyildizi", "element", "enerji", "cark"),
    "takimyildizi": ("element", "enerji", "cark"),
    "enerji": ("takimyildizi", "element", "cark"),
    "element": ("takimyildizi", "enerji", "cark"),
}

# Bir görselin altı sahnelik bir videoda en fazla kaç kez görünebileceği.
EN_FAZLA_TEKRAR = 2


def _gorsel_uygun(gorsel: str, sahne: "Sahne") -> bool:
    """Bu sahnede o görsel çizilebilir mi."""
    if gorsel == "ikili":
        return len(sahne.burclar) >= 2
    if gorsel == "tek":
        return len(sahne.burclar) >= 1
    if gorsel == "sayi":
        # `sayi` boş bir metin olarak geliyor, None olarak değil: `is not None`
        # her sahnede doğru dönüyordu ve sayısız bir sahneye sayı kurulumu
        # atanabiliyordu — ekranda boş bir halka kalıyordu.
        return bool(sahne.sayi)
    if gorsel == "element":
        return bool(sahne.burclar)
    return True


def gorselleri_cesitle(sahneler: list["Sahne"]) -> list["Sahne"]:
    """Arka arkaya ve fazla tekrar eden görselleri değiştirir.

    İki kural:

      1. Hiçbir görsel bir öncekiyle aynı olamaz. Ekranın değişmediği bir
         geçiş, sahne değiştiğini izleyiciye hiç haber vermiyor.
      2. Hiçbir görsel `EN_FAZLA_TEKRAR`'dan fazla kullanılamaz. Sadece
         art arda olmayı engellemek yetmiyordu: "tek, çark, tek, çark, tek"
         de tek bir görsele bakmak gibi duruyor.

    İlk sahne hiç değiştirilmiyor. Kancanın görseli, videonun kapak karesini
    de belirliyor ve o kare akışta durup durmamaya karar verdiren şey.
    """
    if not sahneler:
        return sahneler

    sayac: dict[str, int] = {}
    onceki = ""
    cikti: list["Sahne"] = []

    for sira, sahne in enumerate(sahneler):
        gorsel = sahne.gorsel
        bozuk = sira > 0 and (gorsel == onceki or sayac.get(gorsel, 0) >= EN_FAZLA_TEKRAR)

        if bozuk:
            for aday in _GORSEL_ALTERNATIF.get(gorsel, ()):
                if aday == onceki:
                    continue
                if sayac.get(aday, 0) >= EN_FAZLA_TEKRAR:
                    continue
                if not _gorsel_uygun(aday, sahne):
                    continue
                gorsel = aday
                break
            else:
                # Hiçbir alternatif kalmadıysa yalnızca "öncekiyle aynı
                # olmasın" kuralına düşülüyor: tekrar sayısını aşmak,
                # üst üste aynı ekranı göstermekten iyi.
                for aday in _GORSEL_ALTERNATIF.get(gorsel, ()):
                    if aday != onceki and _gorsel_uygun(aday, sahne):
                        gorsel = aday
                        break

        if gorsel != sahne.gorsel:
            sahne = replace(sahne, gorsel=gorsel)

        sayac[gorsel] = sayac.get(gorsel, 0) + 1
        onceki = gorsel
        cikti.append(sahne)

    return cikti


# ── Formatlar ───────────────────────────────────────────────


def _element(veri: dict, burc_anahtari: str) -> str:
    for b in veri["signs"]:
        if b["sign"] == burc_anahtari:
            return (b.get("element") or "").lower()
    return ""


def _burc_uyumu(veri: dict) -> Gonderi:
    """İlişki formatı: iki burç, bir soru, bir puan ve bir açıklama.

    Reels'te en çok yorum alan konu bu: cevabı herkeste hazır ve herkes
    kendini ya da partnerini arıyor.
    """
    cift = veri["pair"]
    a, b = cift["aNameTr"], cift["bNameTr"]
    a_key, b_key = cift["a"], cift["b"]
    puan = str(cift["score"])
    tohum = _gun_sayisi(veri["date"])
    ikili = (a_key, b_key)

    kurgu = Kurgu()

    kanca = _sec(
        [
            f"{a} ve {b} gerçekten uyumsuz mu?",
            f"{a} ile {b} bir arada yürür mü, yoksa herkes mi yanılıyor?",
            f"{a} ve {b} çiftine neden hep 'olmaz' deniyor?",
        ],
        tohum,
    )
    kurgu.anlat(kanca, tur=KANCA, gorsel="ikili", burclar=ikili, vurgular=(a, b))

    a_el, b_el = _element(veri, a_key), _element(veri, b_key)
    if a_el and b_el and a_el != b_el:
        merak = f"İlk bakışta öyle görünüyor: {a_el} elementi ile {b_el} elementi aynı hızda ilerlemiyor."
    else:
        merak = "İlk bakışta öyle görünüyor, çünkü ikisi de aynı şeyi farklı yerden istiyor."
    kurgu.anlat(merak, tur=MERAK, gorsel="ikili", burclar=ikili, rozet="İLK BAKIŞ")

    kurgu.anlat(
        f"Ama uyum tablosu bu ikiliye yüz üzerinden {puan} veriyor.",
        tur=BILGI,
        gorsel="sayi",
        burclar=ikili,
        sayi=puan,
        rozet="UYUM PUANI",
        vurgular=(puan,),
    )

    # Sitenin özeti ve bölümleri: hangisi tekrar değilse o anlatılıyor.
    havuz = [cift.get("summary", "")] + [
        bolum.get("body", "") for bolum in cift.get("sections", [])
    ]
    # Tek bir analiz sahnesi: iki tanesi videoyu kırk saniyenin üstüne
    # çıkarıyor ve Reels'te tamamlanma oranı orada düşüyor. Söylenecek şey
    # zaten sitede duruyor, video onun sebebini veriyor.
    for aday in havuz:
        if kurgu.veri([aday], sinir=120, tur=ACIKLAMA, gorsel="ikili", burclar=ikili,
                      rozet="ANALİZ"):
            break

    kurgu.anlat(
        "Çünkü bu puan yalnızca iki güneş burcuna bakıyor; "
        "Ay, Venüs ve Mars ikinizde de bambaşka burçlarda olabilir.",
        tur=SONUC,
        gorsel="takimyildizi",
        burclar=ikili,
        rozet="ASIL MESELE",
    )

    kurgu.anlat(
        _sec(CAGRILAR["synastry"], tohum) + " " + _sec(YORUM_SORULARI, tohum + 1),
        tur=CAGRI,
        gorsel="ikili",
        burclar=ikili,
        rozet="ASTROVA",
    )

    return Gonderi(
        format="burc_uyumu",
        tarih=veri["date"],
        sahneler=gorselleri_cesitle(kurgu.sahneler),
        konu=f"uyum:{a_key}-{b_key}",
        baslik=f"{a} ve {b} uyumu",
        kategori="iliski",
        aciklama=_aciklama(
            kanca,
            [
                f"Uyum tabloları {puan}/100 diyor. Ama o puan sadece iki güneş "
                "burcuna bakıyor — yani 144 ihtimalden birine.",
                "Gerçek uyum iki doğum haritasını yan yana koyunca çıkıyor. Ay, "
                "Venüs ve Mars ikinizde de bambaşka burçlarda olabilir; asıl fark "
                "orada. İkinizin doğum tarihini girmen yetiyor.",
            ],
            _sec(YORUM_SORULARI, tohum + 1),
            "💜 astro-va.com — ücretsiz burç uyumu",
            tohum + 1,
        ),
        etiketler=_etiketler("iliski", [a, b]),
        hedef=veri["links"]["synastry"],
    )


def _gunun_burclari(veri: dict) -> Gonderi:
    """Günlük format: dört burç, dört ayrı cümle, her biri kendi sembolüyle."""
    tohum = _gun_sayisi(veri["date"])
    kurgu = Kurgu()

    kanca = _sec(
        [
            "Bugün üç burç için gün, planladıklarından farklı ilerliyor.",
            "Bugün üç burcun ritmi değişiyor. Seninki listede mi?",
            "Bugün bazı burçlar için küçük bir karar, günün tamamını çeviriyor.",
        ],
        tohum,
    )
    kurgu.anlat(kanca, tur=KANCA, gorsel="cark", rozet=veri.get("dateTr", "BUGÜN"))

    # Üç burç: dördüncüsü videoyu kırk saniyeye taşıyor ve tamamlanma oranı
    # düşüyor. Kalan burçlar zaten sitede ve videonun işi oraya göndermek.
    secilenler: list[dict] = []
    for burc in veri["signs"]:
        if len(secilenler) >= 3:
            break
        ad = burc["nameTr"]
        eklendi = kurgu.veri(
            [burc.get("advice", ""), burc.get("summary", ""), burc.get("headline", "")],
            sinir=120,
            tur=BILGI,
            gorsel="tek",
            burclar=(burc["sign"],),
            rozet=ad.upper(),
            vurgular=(ad,),
        )
        if eklendi:
            # Burç adı cümlenin başına sonradan ekleniyor: süzgeç adı değil,
            # cümlenin bilgisini karşılaştırmalı.
            son = kurgu.sahneler[-1]
            govde = kucult(son.konusma[0]) + son.konusma[1:]
            # Cümle zaten "Bugün" ile başlıyorsa öneke "bugün" koymak
            # "bugün: bugün" üretiyor — sitenin öğütleri çoğu gün böyle
            # başlıyor ve bu, videoyu şablon gibi gösteren cinsten bir hata.
            onek = f"{ad} için:" if govde.startswith("bugün") else f"{ad} için bugün:"
            son.konusma = f"{onek} {govde}"
            secilenler.append(burc)

    adlar = ", ".join(b["nameTr"] for b in secilenler)
    kalan = 12 - len(secilenler)

    kurgu.anlat(
        f"Aynı gün, kalan {kalan} burçta {kalan} bambaşka hikâye anlatıyor.",
        tur=SONUC,
        gorsel="cark",
        rozet="VE DİĞERLERİ",
    )
    kurgu.anlat(
        _sec(CAGRILAR["daily"], tohum) + " " + _sec(YORUM_SORULARI_LISTE, tohum),
        tur=CAGRI,
        gorsel="cark",
        rozet="ASTROVA",
    )

    return Gonderi(
        format="gunun_burclari",
        tarih=veri["date"],
        sahneler=gorselleri_cesitle(kurgu.sahneler),
        konu="gunluk:" + ",".join(b["sign"] for b in secilenler),
        baslik=f"Bugün: {adlar}",
        kategori="gunluk",
        aciklama=_aciklama(
            kanca,
            [
                f"Videoda {adlar} var. Kalan {kalan} burcun bugünkü yorumu da "
                "sitede duruyor — üyelik yok, ücretsiz.",
                "Güneş burcun hikâyenin sadece başlangıcı. Ay burcun, Merkür'ün ve "
                "yükselenin bambaşka burçlarda olabilir; asıl seni anlatan o üçü.",
            ],
            _sec(YORUM_SORULARI, tohum),
            "🔮 astro-va.com — ücretsiz günlük burç yorumu",
            tohum,
        ),
        etiketler=_etiketler("gunluk", [b["nameTr"] for b in secilenler]),
        hedef=veri["links"]["daily"],
    )


def _tek_burc(veri: dict) -> Gonderi:
    odak = veri["focus"]
    burc = next(b for b in veri["signs"] if b["sign"] == odak["sign"])
    ad = burc["nameTr"]
    tohum = _gun_sayisi(veri["date"])
    kurgu = Kurgu()

    kanca = _sec(
        [
            f"{ad} burcuysan bugünü bir kenara not et.",
            f"Bugün {ad} burçları için sıradan bir gün değil.",
            f"{ad} burcuysan bugün fark ettiğin o his tesadüf değil.",
        ],
        tohum,
    )
    kurgu.anlat(kanca, tur=KANCA, gorsel="tek", burclar=(burc["sign"],), vurgular=(ad,))
    kurgu.anlat(
        "Çünkü günün havası tam da senin doğal ritmine denk geliyor.",
        tur=MERAK,
        gorsel="enerji",
        burclar=(burc["sign"],),
        rozet="NEDEN",
    )

    for baslik, alan, sinir in (
        ("BUGÜN", "summary", 145),
        ("ÖNERİ", "advice", 120),
        ("BAŞLIK", "headline", 120),
    ):
        if len(kurgu.sahneler) >= 4:
            break
        kurgu.veri(
            [burc.get(alan, "")],
            sinir=sinir,
            tur=BILGI,
            gorsel="tek",
            burclar=(burc["sign"],),
            rozet=baslik,
        )

    kurgu.anlat(
        f"Ama bu yorum {ad} burcunda doğan herkes için aynı; doğum haritan sadece senin.",
        tur=SONUC,
        gorsel="takimyildizi",
        burclar=(burc["sign"],),
        rozet="AMA",
    )
    kurgu.anlat(
        _sec(CAGRILAR["natal"], tohum) + " " + _sec(YORUM_SORULARI, tohum + 2),
        tur=CAGRI,
        gorsel="tek",
        burclar=(burc["sign"],),
        rozet="ASTROVA",
    )

    return Gonderi(
        format="tek_burc",
        tarih=veri["date"],
        sahneler=gorselleri_cesitle(kurgu.sahneler),
        konu=f"tekburc:{burc['sign']}",
        baslik=f"{ad} burcu bugün",
        kategori="gunluk",
        aciklama=_aciklama(
            kanca,
            [
                sadelestir(_tek_cumle(burc.get("summary", ""), 220)),
                f"Ama bu yorum {ad} burcunda doğan herkes için aynı. Doğum haritan "
                "sadece senin: Ay'ın, Merkür'ün ve yükselenin bambaşka burçlarda "
                "olabilir ve asıl fark orada çıkıyor.",
            ],
            _sec(YORUM_SORULARI, tohum + 2),
            "✨ astro-va.com — ücretsiz doğum haritası",
            tohum + 2,
        ),
        etiketler=_etiketler("gunluk", [ad]),
        hedef=burc["url"],
    )


def _yukselen(veri: dict) -> Gonderi:
    tohum = _gun_sayisi(veri["date"])
    kurgu = Kurgu()

    kanca = _sec(
        [
            "Güneş burcun sana hiç uymuyorsa sorun sende değil.",
            "Burcunu söylediğinde insanlar şaşırıyorsa sebebi bu olabilir.",
            "Çoğu kişi kendini yanlış burçta arıyor.",
        ],
        tohum,
    )
    kurgu.anlat(kanca, tur=KANCA, gorsel="enerji", rozet="YÜKSELEN")
    kurgu.anlat(
        "Çünkü insanların sende ilk gördüğü şey güneş burcun değil, yükselenin.",
        tur=MERAK,
        gorsel="cark",
        rozet="NEDEN",
    )
    kurgu.anlat(
        "Güneş burcun doğum tarihinden çıkıyor; yükselenin ise doğum saatinden "
        "ve her iki saatte bir değişiyor.",
        tur=BILGI,
        gorsel="takimyildizi",
        rozet="FARK",
    )
    kurgu.anlat(
        "Yani aynı gün doğan iki kişi, saatleri farklıysa dışarıdan bambaşka görünebilir.",
        tur=ACIKLAMA,
        gorsel="cark",
        rozet="SONUÇ",
    )
    kurgu.anlat(
        "Doğum saatinin dört dakika şaşması bile yükseleni bir derece kaydırıyor.",
        tur=SONUC,
        gorsel="sayi",
        sayi="4dk",
        rozet="DİKKAT",
        vurgular=("dört",),
    )
    kurgu.anlat(
        _sec(CAGRILAR["rising"], tohum) + " " + _sec(YORUM_SORULARI, tohum + 1),
        tur=CAGRI,
        gorsel="enerji",
        rozet="ASTROVA",
    )

    return Gonderi(
        format="yukselen",
        tarih=veri["date"],
        sahneler=gorselleri_cesitle(kurgu.sahneler),
        konu="yukselen",
        baslik="Yükselen burç",
        kategori="bilgi",
        aciklama=_aciklama(
            kanca,
            [
                "Güneş burcun doğum tarihinden çıkıyor. Yükselenin ise doğum "
                "saatinden ve her iki saatte bir değişiyor: aynı gün doğan iki kişi, "
                "saatleri farklıysa dışarıdan bambaşka görünebiliyor.",
                "Yükselen, insanların sende ilk gördüğü şey. Doğum saatinin dört "
                "dakika şaşması bile onu kaydırıyor, o yüzden kimlikteki saati kullan.",
            ],
            _sec(YORUM_SORULARI, tohum + 1),
            "⬆️ astro-va.com — ücretsiz yükselen burç hesaplama",
            tohum + 3,
        ),
        etiketler=_etiketler("bilgi", []),
        hedef=veri["links"]["rising"],
    )


def _dogum_haritasi(veri: dict) -> Gonderi:
    tohum = _gun_sayisi(veri["date"])
    kurgu = Kurgu()

    kanca = _sec(
        [
            "Güneş burcun, doğum haritanın sadece onda biri.",
            "Burcunu biliyorsun ama haritanın dokuz parçasını kimse söylemiyor.",
            "Astrolojide en çok bilinen şey, en az bilgi veren şey.",
        ],
        tohum,
    )
    kurgu.anlat(kanca, tur=KANCA, gorsel="takimyildizi", rozet="DOĞUM HARİTASI")
    kurgu.anlat(
        "Haritanda on gezegen var ve güneş onlardan yalnızca biri.",
        tur=MERAK,
        gorsel="sayi",
        sayi="10",
        rozet="GEZEGEN",
        vurgular=("on",),
    )
    kurgu.anlat(
        "Ay burcun neye ihtiyaç duyduğunu, Merkür nasıl anlattığını, "
        "Venüs nasıl sevdiğini gösteriyor.",
        tur=BILGI,
        gorsel="cark",
        rozet="NE ANLATIR",
    )
    kurgu.anlat(
        "Bir de evler var: burç nasıl davrandığını söylüyor, ev ise hayatının neresinde.",
        tur=ACIKLAMA,
        gorsel="takimyildizi",
        rozet="EVLER",
    )
    kurgu.anlat(
        "Hepsi doğum tarihin, saatin ve şehrinle hesaplanıyor.",
        tur=SONUC,
        gorsel="enerji",
        rozet="NASIL",
    )
    kurgu.anlat(
        _sec(CAGRILAR["natal"], tohum) + " " + _sec(YORUM_SORULARI, tohum),
        tur=CAGRI,
        gorsel="cark",
        rozet="ASTROVA",
    )

    return Gonderi(
        format="dogum_haritasi",
        tarih=veri["date"],
        sahneler=gorselleri_cesitle(kurgu.sahneler),
        konu="natal",
        baslik="Doğum haritası",
        kategori="bilgi",
        aciklama=_aciklama(
            kanca,
            [
                "Ay burcun neye ihtiyaç duyduğunu, Merkür nasıl anlattığını, Venüs "
                "nasıl sevdiğini, Mars neye kızdığını gösteriyor.",
                "Bir de evler var: burç nasıl davrandığını söylüyor, ev ise bunu "
                "hayatının hangi alanında yaptığını. Hesaplamak için doğum tarihin, "
                "saatin ve şehrin yeterli — üyelik yok, kesilmiş bölüm yok.",
            ],
            _sec(YORUM_SORULARI, tohum),
            "🌙 astro-va.com — ücretsiz doğum haritası",
            tohum + 2,
        ),
        etiketler=_etiketler("bilgi", []),
        hedef=veri["links"]["natal"],
    )


# ── Etiketler ───────────────────────────────────────────────

# Etiketler katman katman seçiliyor: marka, konu, burç ve keşif. Her videoya
# aynı otuz etiketi yapıştırmak bugün erişim getirmiyor, tekrar sinyali
# veriyor — Instagram konuyu zaten metinden çıkarıyor.
ETIKET_MARKA = ["astrova"]
ETIKET_GENEL = ["astroloji", "burçlar"]
ETIKET_KONU = {
    "iliski": ["burçuyumu", "sinastri", "ilişkiastrolojisi"],
    "gunluk": ["günlükburç", "burçyorumları", "günlükastroloji"],
    "bilgi": ["doğumharitası", "yükselenburç", "astrolojibilgi"],
}
ETIKET_KESIF = ["keşfet", "astrolojitürkiye", "burçözellikleri"]


# Keşfete düşmenin tek yolu, videonun izlendikten sonra da bir şey
# yapılmasını sağlamak: yorum, kaydetme, paylaşma. Üçü de akışta gösterim
# almanın sinyali ve üçü de açıklamada istenmezse çoğunlukla yapılmıyor.
#
# İstek tek satır ve videonun konusuna bağlı — "beğenmeyi unutmayın" gibi
# hiçbir şey söylemeyen bir kalıp, açıklamanın en çok atlanan kısmı.
KAYDET_ISTEKLERI = (
    "Kaydet, bir dahaki sefere aramak zorunda kalma.",
    "Burcunu okuduysan kaydet; yarın yine lazım olacak.",
    "Aklında kalsın diye kaydet, paylaşmak istersen etiketle.",
    "Bu videoyu, burcunu merak eden birine gönder.",
)


def _aciklama(
    kanca: str,
    govde: list[str],
    soru: str,
    baglanti: str,
    tohum: int,
) -> str:
    """Açıklamayı tek bir yerden kurar.

    Sıra bilinçli ve her satırın bir işi var:

      1. **Kanca** — Instagram açıklamanın yalnızca ilk satırını gösteriyor;
         "devamı" düğmesine basılmasını sağlayan tek şey o satır.
      2. **Gövde** — videoda söylenenin yazılı hâli. Sessiz izleyen kişi
         (çoğunluk) videoyu buradan anlıyor.
      3. **Soru** — yorum getiriyor.
      4. **Kaydetme isteği** — kaydetme ve paylaşma, keşfete düşmenin en
         güçlü sinyali; istenmezse yapılmıyor.
      5. **Bağlantı** — en sonda, çünkü siteye gitmek akıştan çıkmak demek
         ve önce videonun kendi işini bitirmesi gerekiyor.
    """
    paragraflar = [kanca.strip()]
    paragraflar += [p.strip() for p in govde if p and p.strip()]
    paragraflar.append(soru.strip())
    paragraflar.append(KAYDET_ISTEKLERI[tohum % len(KAYDET_ISTEKLERI)])
    paragraflar.append(baglanti.strip())
    return ("\n\n").join(paragraflar)


def _etiketler(kategori: str, burclar: list[str]) -> list[str]:
    """Kategoriye ve videoda geçen burçlara göre etiket seti.

    Her videoda aynı liste çıkmıyor: burçlar değiştikçe set de değişiyor ve
    keşif etiketlerinden yalnızca ikisi alınıyor.
    """
    etiketler = list(ETIKET_MARKA) + list(ETIKET_GENEL)
    etiketler += ETIKET_KONU.get(kategori, ETIKET_KONU["gunluk"])[:2]
    for ad in burclar[:2]:
        etiket = BURC_ETIKETI.get(ad)
        if etiket and etiket not in etiketler:
            etiketler.append(etiket)
    tohum = len(burclar) + len(kategori)
    etiketler.append(ETIKET_KESIF[tohum % len(ETIKET_KESIF)])
    etiketler.append(ETIKET_KESIF[(tohum + 1) % len(ETIKET_KESIF)])
    return etiketler


URETICILER = {
    "gunun_burclari": _gunun_burclari,
    "burc_uyumu": _burc_uyumu,
    "yukselen": _yukselen,
    "tek_burc": _tek_burc,
    "dogum_haritasi": _dogum_haritasi,
}

# Günün üç paylaşımı bu sıradan seçiliyor. Sıra bilinçli: günlük veri, ilişki
# ve açıklayıcı bilgi birbirini izliyor, yani aynı gün üç ayrı sebeple
# gelinmiş oluyor.
SIRA = ["gunun_burclari", "burc_uyumu", "yukselen", "tek_burc", "dogum_haritasi"]


def gunun_gonderisi(
    veri: dict, format_zorla: str | None = None, kaydir: int = 0
) -> Gonderi:
    """Günün formatını siteden okur; istenirse zorlanır ya da sırada kaydırılır."""
    secim = format_zorla or veri.get("format") or "gunun_burclari"
    if not format_zorla and kaydir:
        yer = SIRA.index(secim) if secim in SIRA else 0
        secim = SIRA[(yer + kaydir) % len(SIRA)]
    gonderi = URETICILER.get(secim, _gunun_burclari)(veri)
    gonderi.sahne_metinleri = [s.konusma for s in gonderi.sahneler]
    return gonderi
