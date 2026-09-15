"""Senaryo motoru: bir Reels'in ne anlatacağı, hangi sırayla ve hangi görselle.

İlk hâl bir senaryo motoru değildi, bir cümle listesiydi. İkinci hâl bir
hikâye iskeleti kurdu ama iskelet sabitti: her video altı sahne, her sahne
aynı işlevde, her formatın üç kancası. Günde üç video üreten bir sistemde
sabit iskelet üçüncü haftada şablon gibi görünmeye başlıyor — cümleler farklı,
ritim aynı.

Buradaki kurgu yedi vuruşlu ve **esnek**:

    KANCA      merak ya da iddia — ilk üç saniye
    MERAK      neden bakmaya devam etmeli
    SÖZ        bu videonun vereceği şey (kancanın karşılığı)
    BİLGİ      asıl veri (siteden gelen)
    DÖNÜŞ      beklenmeyen taraf — videonun döndüğü yer
    SONUÇ      izleyicinin kendisiyle kurduğu bağ
    ÇAĞRI      tek ve net bir adım

Esnek olmasının sebebi §4: her Reel aynı uzunlukta olmak zorunda değil.
İskelet kurulduktan sonra `uzunluga_indir` gereksiz vuruşu düşürüyor —
yalnızca süre dolduran bir cümle, videoyu uzatmaktan başka bir şey yapmıyor
ve Reels'te uzunluk tamamlanma oranıyla doğrudan ters çalışıyor.

Her sahne **tam bir cümle** konuşuyor. Ekrana bölünmesi ayrı bir iş
(`altyazi.py`) ve orada da kelime kelime değil, anlam öbeği olarak bölünüyor.

Her sahnenin bir de görseli var (`gorsel` alanı): sahne neyi anlatıyorsa onu
gösteren bir kurulum. Bütün video boyunca aynı arka planı göstermek, videoyu
"arka plan + altyazı" hissine düşüren şeydi.

Metnin bilgisi hâlâ siteden geliyor; burada yeniden yazılan tek şey o bilgiyi
saran cümleler. Paylaşımı görüp astro-va.com'a gelen kişi orada aynı yorumu
buluyor. Sitede olmayan hiçbir astrolojik iddia burada üretilmiyor.
"""
from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass, field, replace

from .ayar import Ayarlar
from .cagri import Cagri, cagri_sec
from .kanca import Kanca, kanca_sec
from .kimlik import (
    DONUSUM,
    ERISIM,
    ETKILESIM,
    KAYDETME,
    PAYLASIM,
    TRAFIK,
    Hedef,
    hedef_sec,
)
from .metin import TekrarSuzgeci, agirlik, cumlelere_bol, kucult, sadelestir

# ── Sahne modeli ────────────────────────────────────────────

# Sahne türleri: hikâyenin vuruşları. Görsel çeşitlemesi ve uzunluk indirimi
# bunlara bakıyor.
KANCA = "kanca"
MERAK = "merak"
SOZ = "soz"
BILGI = "bilgi"
ACIKLAMA = "aciklama"
DONUS = "donus"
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
    # Görsel kurulum: "ikili", "tek", "cark", "sayi", "takimyildizi", "enerji",
    # "element"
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
    # Ölçüm tarafının okuduğu alanlar. Senaryo ile kimlik aynı yerde
    # kuruluyor: hangi kancanın hangi sonucu getirdiği ancak ikisi birlikte
    # kaydedilirse bilinebiliyor.
    amac: str = ERISIM
    hedef_nesnesi: Hedef | None = None
    kanca_kimlik: str = ""
    kanca_kategori: str = ""
    cagri_kimlik: str = ""
    cagri_turu: str = ""
    aciklama_varyanti: str = ""
    uzunluk: str = "orta"
    seri: str = ""

    @property
    def anlatim(self) -> str:
        return " ".join(sahne.konusma for sahne in self.sahneler)

    @property
    def gorsel_varyanti(self) -> str:
        """Kapak karesini belirleyen ilk sahnenin görseli.

        Videonun akışta durdurup durdurmadığına karar veren kare bu; varyant
        karşılaştırması da onu ölçüyor.
        """
        return self.sahneler[0].gorsel if self.sahneler else ""


# ── Bağlam ──────────────────────────────────────────────────


@dataclass
class Baglam:
    """Bir üretimin kararları: hangi slot, hangi amaç, hangi varyantlar.

    Planlayıcı (`plan.py`) dolduruyor, format fonksiyonları okuyor. Formatların
    kendi içinde tarih aritmetiği yapması yerine tek yerden gelmesi, aynı günün
    üç videosunun birbirinden farklı varyant seçmesini mümkün kılıyor.
    """

    tarih: str
    slot: int = 1
    amac: str = ERISIM
    tohum: int = 0
    uzunluk: str = "orta"
    aciklama_varyanti: str = "baglam"
    tercih_kanca_kategori: str = ""
    tercih_cagri_turu: str = ""
    kullanilmis_kanca: dict[str, str] = field(default_factory=dict)
    kullanilmis_cagri: dict[str, str] = field(default_factory=dict)
    seri: str = ""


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
    istek = urllib.request.Request(adres, headers={"User-Agent": "astrova-sosyal/3"})
    with urllib.request.urlopen(istek, timeout=30) as cevap:
        govde = json.loads(cevap.read().decode("utf-8"))
    if not govde.get("success"):
        raise RuntimeError(f"Site içerik vermedi: {govde}")
    return govde["data"]


def gun_sayisi(tarih: str) -> int:
    """Tarihten türeyen sayı. Varyant seçimleri buna bakıyor: aynı gün her
    çalıştırmada aynı sonuç, ertesi gün başkası."""
    try:
        y, a, g = (int(p) for p in tarih.split("-"))
    except ValueError:
        return 0
    return y * 372 + a * 31 + g


# Eski ad; dışarıdan çağıran kalmadı ama tek harflik bir yeniden adlandırma
# için geçmişi kırmaya değmez.
_gun_sayisi = gun_sayisi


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

    def anlat_ilk(self, adaylar: list[str], **kwargs) -> Sahne | None:
        """Adaylardan söylenmemiş olanı anlatır; hepsi tekrarsa sahne kurmaz.

        Kanca bankası büyüdükçe ortaya çıkan sorun: bir kanca, kendinden
        sonraki merak cümlesiyle neredeyse aynı şeyi söyleyebiliyor ("insanların
        sende ilk gördüğü şey hangi burcun?" → "çünkü insanların sende ilk
        gördüğü şey yükselenin"). İkisi de bizim yazdığımız cümleler olduğu
        için `veri` süzgecine takılmıyorlardı; burada takılıyorlar.
        """
        for aday in adaylar:
            if aday and not self.suzgec.tekrar_mi(_nokta(aday)):
                return self.anlat(aday, **kwargs)
        return None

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


# ── Uzunluk ─────────────────────────────────────────────────
#
# §4: içerik gerektiği kadar uzun olsun, sabit şablona körü körüne bağlı
# kalınmasın. Uzunluk üç kademede tutuluyor çünkü ölçülebilir olması gerekiyor:
# "27.4 saniyelik video" bir varyant değil, "kısa video" bir varyant.

UZUNLUK_SAHNE = {"kisa": 5, "orta": 6, "uzun": 7}

# Hangi vuruş önce düşer. Sıra, o vuruşun hikâyeye kattığı şeyin azlığına
# göre: söz kancanın içinde zaten geçiyor, açıklama bilginin uzatılmışı,
# merak kancanın devamı. Kanca, bilgi, dönüş ve çağrı hiç düşmüyor —
# dördünden biri gittiğinde ortada hikâye kalmıyor.
DUSME_SIRASI = (SOZ, ACIKLAMA, MERAK, SONUC)


def uzunluga_indir(sahneler: list[Sahne], uzunluk: str) -> list[Sahne]:
    """Sahneleri hedef uzunluğa indirir; yalnızca süre dolduranı atarak."""
    tavan = UZUNLUK_SAHNE.get(uzunluk, 6)
    if len(sahneler) <= tavan:
        return sahneler

    kalan = list(sahneler)
    for tur in DUSME_SIRASI:
        while len(kalan) > tavan:
            # Aynı türden birden çok sahne varsa sondaki düşüyor: ilki
            # hikâyeyi kuran, sonraki tekrarlayan oluyor.
            yerler = [i for i, s in enumerate(kalan) if s.tur == tur]
            if not yerler:
                break
            kalan.pop(yerler[-1])
        if len(kalan) <= tavan:
            break
    return kalan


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


# ── Ortak yardımcılar ───────────────────────────────────────


def _burc(veri: dict, anahtar: str) -> dict:
    for b in veri.get("signs", []):
        if b.get("sign") == anahtar:
            return b
    return {}


def _element(veri: dict, burc_anahtari: str) -> str:
    return (_burc(veri, burc_anahtari).get("element") or "").lower()


def _odak_burc(veri: dict) -> tuple[str, str]:
    """Günün öne çıkan burcu: (adı, anahtarı).

    Burca bağlı olmayan formatlar (yükselen, doğum haritası, mit/gerçek) da
    kancalarında bir burç adı geçirebilsin diye var. Anlatılan şey herkes
    için aynı; burç adı konunun değil, muhatabın adı — "{ad} burcusun ama
    kimse sana {ad} demiyorsa" cümlesinin arkasındaki video, o cümleyi
    gerçekten karşılıyor.

    Sebebi ölçüm: ilk sekiz videoda kancasında burç adı geçen dördü
    1035–5082 izlenme aldı, geçmeyen dördü 123–498'de kaldı. Odak burcu
    zaten sitenin günlük verisinde duruyor, yeni bir kaynak gerekmiyor.
    """
    odak = veri.get("focus") or {}
    burc = _burc(veri, odak.get("sign") or "")
    if not burc:
        burclar = veri.get("signs") or []
        burc = burclar[0] if burclar else {}
    return burc.get("nameTr") or "", burc.get("sign") or ""


# Elementin ne yaptığı — sitenin kendi uyum metinlerindeki fiillerle aynı
# ("Ateş hızlanmak, toprak sağlamlaştırmak ister", "Biri konuşarak, diğeri
# hissederek çözer"). Burada yeni bir iddia üretilmiyor, sitedeki cümlenin
# kısası kuruluyor: iki tarafın farklı şey söylemesi, videoyu izleyip siteye
# gelen kişinin ilk fark edeceği tutarsızlık olurdu.
ELEMENT_FIILI = {
    "ateş": "hızlanarak",
    "toprak": "sağlamlaştırarak",
    "hava": "konuşarak",
    "su": "hissederek",
}


def _ozellikler(trait: str, ad: str) -> list[str]:
    """Sitenin karakter özetini sayılabilir maddelere böler.

    Site "Koç burcu hızlı karar alır, başlangıç enerjisi yüksektir ve doğrudan
    ilerlemeyi sever." diye yazıyor. Maddeler zaten cümlenin içinde; burada
    yalnızca ayrılıyorlar — yeniden yazılmıyorlar. Yeniden yazmak, sitede
    olmayan bir iddia üretmek olurdu.
    """
    govde = trait.strip().rstrip(".")
    onek = f"{ad} burcu "
    if kucult(govde).startswith(kucult(onek)):
        govde = govde[len(onek):]
    parcalar: list[str] = []
    for parca in govde.split(","):
        for alt in parca.split(" ve "):
            alt = alt.strip(" .").replace(";", ",")
            if len(alt) >= 4:
                parcalar.append(alt)
    return parcalar


def _kanca_kur(kurgu: Kurgu, format_: str, ctx: Baglam, baglam: dict, **gorsel):
    """Kancayı seçer, sahnesini kurar ve sözünü döner."""
    secim, cumle, soz = kanca_sec(
        format_,
        baglam,
        ctx.tohum,
        ctx.kullanilmis_kanca,
        ctx.tercih_kanca_kategori,
    )
    kurgu.anlat(cumle, tur=KANCA, **gorsel)
    return secim, cumle, soz


def _cagri_kur(kurgu: Kurgu, ctx: Baglam, hedef: Hedef, format_: str, **gorsel):
    secim, cumle = cagri_sec(
        ctx.amac,
        hedef,
        format_,
        ctx.tohum,
        ctx.kullanilmis_cagri,
        ctx.tercih_cagri_turu,
    )
    kurgu.anlat(cumle, tur=CAGRI, **gorsel)
    return secim, cumle


def _gonderi(
    *,
    format_: str,
    veri: dict,
    ctx: Baglam,
    kurgu: Kurgu,
    kanca: Kanca,
    kanca_cumlesi: str,
    cagri: Cagri,
    hedef: Hedef,
    konu: str,
    baslik: str,
    kategori: str,
    aciklama_govdesi: list[str],
    etiket_burclari: list[str],
) -> Gonderi:
    """Format fonksiyonlarının ortak son adımı.

    Uzunluk indirimi, görsel çeşitlemesi, açıklama ve etiketler her formatta
    aynı şekilde yapılıyor; her birinde ayrı ayrı yazılmaları, birinde
    unutulmaları demekti.
    """
    sahneler = uzunluga_indir(kurgu.sahneler, ctx.uzunluk)
    sahneler = gorselleri_cesitle(sahneler)

    return Gonderi(
        format=format_,
        tarih=veri["date"],
        sahneler=sahneler,
        konu=konu,
        baslik=baslik,
        kategori=kategori,
        aciklama=aciklama_kur(
            kanca=kanca_cumlesi,
            govde=aciklama_govdesi,
            sahneler=[s.konusma for s in sahneler],
            hedef=hedef,
            amac=ctx.amac,
            varyant=ctx.aciklama_varyanti,
            format_=format_,
            tohum=ctx.tohum,
            cagri_turu=cagri.tur,
        ),
        etiketler=_etiketler(kategori, etiket_burclari),
        hedef=hedef.adres,
        amac=ctx.amac,
        hedef_nesnesi=hedef,
        kanca_kimlik=kanca.kimlik,
        kanca_kategori=kanca.kategori,
        cagri_kimlik=cagri.kimlik,
        cagri_turu=cagri.tur,
        aciklama_varyanti=ctx.aciklama_varyanti,
        uzunluk=ctx.uzunluk,
        seri=ctx.seri,
    )


# ── Formatlar ───────────────────────────────────────────────


def _burc_uyumu(veri: dict, ctx: Baglam) -> Gonderi:
    """İlişki formatı: iki burç, bir soru, bir puan ve bir açıklama.

    Reels'te en çok yorum alan konu bu: cevabı herkeste hazır ve herkes
    kendini ya da partnerini arıyor.
    """
    cift = veri["pair"]
    a, b = cift["aNameTr"], cift["bNameTr"]
    a_key, b_key = cift["a"], cift["b"]
    puan = str(cift["score"])
    ikili = (a_key, b_key)
    hedef = hedef_sec("burc_uyumu", veri)

    kurgu = Kurgu()
    kanca, kanca_cumlesi, soz = _kanca_kur(
        kurgu, "burc_uyumu", ctx, {"a": a, "b": b, "puan": puan},
        gorsel="ikili", burclar=ikili, vurgular=(a, b),
    )

    a_el, b_el = _element(veri, a_key), _element(veri, b_key)
    if a_el and b_el and a_el != b_el:
        merak = f"{a_el.capitalize()} elementi ile {b_el.capitalize()} elementi aynı hızda ilerlemiyor."
    else:
        merak = "İkisi de aynı şeyi istiyor ama farklı yerden istiyor."
    kurgu.anlat(merak, tur=MERAK, gorsel="ikili", burclar=ikili, rozet="İLK BAKIŞ")
    kurgu.anlat_ilk([soz], tur=SOZ, gorsel="element", burclar=ikili, rozet="BU VİDEODA")

    kurgu.anlat(
        f"Uyum tablosu bu ikiliye yüz üzerinden {puan} veriyor.",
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
    for aday in havuz:
        if kurgu.veri([aday], sinir=120, tur=ACIKLAMA, gorsel="ikili", burclar=ikili,
                      rozet="ANALİZ"):
            break

    kurgu.anlat(
        "Ama bu puan yalnızca iki güneş burcuna bakıyor; "
        "Ay, Venüs ve Mars ikinizde de bambaşka burçlarda olabilir.",
        tur=DONUS,
        gorsel="takimyildizi",
        burclar=ikili,
        rozet="ASIL MESELE",
    )
    kurgu.anlat(
        "Yani aynı puanı alan iki çift, aynı ilişkiyi yaşamıyor.",
        tur=SONUC,
        gorsel="enerji",
        burclar=ikili,
        rozet="SENDE",
    )

    cagri, _ = _cagri_kur(kurgu, ctx, hedef, "burc_uyumu",
                          gorsel="ikili", burclar=ikili, rozet="ASTROVA")

    return _gonderi(
        format_="burc_uyumu",
        veri=veri,
        ctx=ctx,
        kurgu=kurgu,
        kanca=kanca,
        kanca_cumlesi=kanca_cumlesi,
        cagri=cagri,
        hedef=hedef,
        konu=f"uyum:{a_key}-{b_key}",
        baslik=f"{a} ve {b} uyumu",
        kategori="iliski",
        aciklama_govdesi=[
            f"{a} + {b} sayfasında bu puanın hangi başlıklardan çıktığı ayrı ayrı "
            "yazıyor: genel uyum, aşk ve duygusal bağ, iletişim, uzun vade. "
            "Videoya bir tanesi sığdı.",
            "144 ikilinin hepsi sitede duruyor; kendi ikilinizi aramanız yeterli.",
        ],
        etiket_burclari=[a, b],
    )


def _gunun_burclari(veri: dict, ctx: Baglam) -> Gonderi:
    """Günlük format: üç burç, üç ayrı cümle, her biri kendi sembolüyle."""
    hedef = hedef_sec("gunun_burclari", veri)
    kurgu = Kurgu()

    burclar = veri["signs"]
    mod = ""
    modlar: dict[str, int] = {}
    for b in burclar:
        if b.get("mood"):
            modlar[b["mood"]] = modlar.get(b["mood"], 0) + 1
    if modlar:
        en_sik = max(modlar.items(), key=lambda x: (x[1], x[0]))
        if en_sik[1] >= 3:
            mod = kucult(en_sik[0])

    ad, anahtar = _odak_burc(veri)
    kanca, kanca_cumlesi, soz = _kanca_kur(
        kurgu, "gunun_burclari", ctx, {"mod": mod, "ad": ad},
        gorsel="cark", rozet=veri.get("dateTr", "BUGÜN"),
    )
    kurgu.anlat_ilk([soz], tur=SOZ, gorsel="takimyildizi", rozet="BU VİDEODA")

    # Kanca "üç burcun modu aynı" diyorsa anlatılan üç burç da gerçekten o
    # moddan olmalı. §3: kanca videoda verilen sözle uyuşmak zorunda —
    # uyuşmadığında kanca tık tuzağına dönüyor ve bunu izleyici anlıyor.
    if kanca.kimlik == "gun-sasirtan" and mod:
        ayni = [b for b in burclar if kucult(b.get("mood", "")) == mod]
        if len(ayni) >= 3:
            burclar = ayni

    # Aynı kural adıyla anılan burç için de geçerli: kanca "bugün {ad}"
    # diyorsa o burç anlatılan üçün içinde olmalı. Sitenin sıralaması odak
    # burcunu genelde zaten başa koyuyor ama "genelde" bir garanti değil ve
    # garantisi olmayan bir söz, tutulmayacağı gün tık tuzağına dönüyor.
    if "ad" in kanca.gereken and anahtar:
        burclar = [b for b in burclar if b.get("sign") == anahtar] + [
            b for b in burclar if b.get("sign") != anahtar
        ]

    # Üç burç: dördüncüsü videoyu kırk saniyeye taşıyor ve tamamlanma oranı
    # düşüyor. Kalan burçlar zaten sitede ve videonun işi oraya göndermek.
    secilenler: list[dict] = []
    for burc in burclar:
        if len(secilenler) >= 3:
            break
        ad = burc["nameTr"]
        eklendi = kurgu.veri(
            [burc.get("advice", ""), burc.get("summary", "")],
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
        tur=DONUS,
        gorsel="cark",
        rozet="VE DİĞERLERİ",
    )
    kurgu.anlat(
        "Seninki bu üçünden biri değilse, onunki de aynı yerde yazılı.",
        tur=SONUC,
        gorsel="takimyildizi",
        rozet="SENDE",
    )
    cagri, _ = _cagri_kur(kurgu, ctx, hedef, "gunun_burclari", gorsel="cark", rozet="ASTROVA")

    return _gonderi(
        format_="gunun_burclari",
        veri=veri,
        ctx=ctx,
        kurgu=kurgu,
        kanca=kanca,
        kanca_cumlesi=kanca_cumlesi,
        cagri=cagri,
        hedef=hedef,
        konu="gunluk:" + ",".join(b["sign"] for b in secilenler),
        baslik=f"Bugün: {adlar}",
        kategori="gunluk",
        aciklama_govdesi=[
            f"Videoda {adlar} var. Kalan {kalan} burcun bugünkü yorumu da sitede "
            "duruyor — üyelik yok, ücretsiz.",
            "Güneş burcun hikâyenin sadece başlangıcı: Ay burcun, Merkür'ün ve "
            "yükselenin bambaşka burçlarda olabilir.",
        ],
        etiket_burclari=[b["nameTr"] for b in secilenler],
    )


def _tek_burc(veri: dict, ctx: Baglam) -> Gonderi:
    odak = veri["focus"]
    burc = _burc(veri, odak["sign"]) or veri["signs"][0]
    ad = burc["nameTr"]
    anahtar = burc["sign"]
    hedef = hedef_sec("tek_burc", veri, {"burc": anahtar, "burc_adresi": burc.get("url", "")})

    kurgu = Kurgu()
    kanca, kanca_cumlesi, soz = _kanca_kur(
        kurgu, "tek_burc", ctx, {"ad": ad, "mod": kucult(burc.get("mood", ""))},
        gorsel="tek", burclar=(anahtar,), vurgular=(ad,),
    )
    kurgu.anlat(
        "Çünkü günün havası tam da senin doğal ritmine denk geliyor.",
        tur=MERAK,
        gorsel="enerji",
        burclar=(anahtar,),
        rozet="NEDEN",
    )
    kurgu.anlat_ilk([soz], tur=SOZ, gorsel="takimyildizi", burclar=(anahtar,), rozet="BU VİDEODA")

    for baslik, alan, sinir in (
        ("BUGÜN", "summary", 145),
        ("ÖNERİ", "advice", 120),
    ):
        if len([s for s in kurgu.sahneler if s.tur == BILGI]) >= 2:
            break
        kurgu.veri(
            [burc.get(alan, "")],
            sinir=sinir,
            tur=BILGI,
            gorsel="tek",
            burclar=(anahtar,),
            rozet=baslik,
        )

    kurgu.anlat(
        f"Ama bu yorum {ad} burcunda doğan herkes için aynı; doğum haritan sadece senin.",
        tur=DONUS,
        gorsel="takimyildizi",
        burclar=(anahtar,),
        rozet="AMA",
    )
    cagri, _ = _cagri_kur(kurgu, ctx, hedef, "tek_burc",
                          gorsel="tek", burclar=(anahtar,), rozet="ASTROVA")

    return _gonderi(
        format_="tek_burc",
        veri=veri,
        ctx=ctx,
        kurgu=kurgu,
        kanca=kanca,
        kanca_cumlesi=kanca_cumlesi,
        cagri=cagri,
        hedef=hedef,
        konu=f"tekburc:{anahtar}",
        baslik=f"{ad} burcu bugün",
        kategori="gunluk",
        aciklama_govdesi=[
            f"{ad} burcunun bugünü sitede tam hâliyle duruyor: günün teması, öneri, "
            "mod ve uyumlu burç. Her sabah yenileniyor, dünküyle karışmıyor.",
            "Günlük yorum bir burcun tamamına yazılıyor. Seni ayıran kısım "
            "yükselenin ve o doğum saatinden çıkıyor — iki saatte bir değişiyor.",
        ],
        etiket_burclari=[ad],
    )


def _yukselen(veri: dict, ctx: Baglam) -> Gonderi:
    hedef = hedef_sec("yukselen", veri)
    kurgu = Kurgu()

    ad, anahtar = _odak_burc(veri)
    kanca, kanca_cumlesi, soz = _kanca_kur(
        kurgu, "yukselen", ctx, {"ad": ad},
        gorsel="enerji", rozet="YÜKSELEN", burclar=(anahtar,), vurgular=(ad,),
    )
    kurgu.anlat_ilk(
        [
            "Çünkü insanların sende ilk gördüğü şey güneş burcun değil, yükselenin.",
            "Çünkü tanıştığın kişinin ilk okuduğu şey, senin en son baktığın yer.",
            "Sebebi haritanın en hızlı değişen köşesinde duruyor.",
        ],
        tur=MERAK,
        gorsel="cark",
        rozet="NEDEN",
    )
    kurgu.anlat_ilk([soz], tur=SOZ, gorsel="takimyildizi", rozet="BU VİDEODA")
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
        tur=DONUS,
        gorsel="sayi",
        sayi="4dk",
        rozet="DİKKAT",
        vurgular=("dört",),
    )
    cagri, _ = _cagri_kur(kurgu, ctx, hedef, "yukselen", gorsel="enerji", rozet="ASTROVA")

    return _gonderi(
        format_="yukselen",
        veri=veri,
        ctx=ctx,
        kurgu=kurgu,
        kanca=kanca,
        kanca_cumlesi=kanca_cumlesi,
        cagri=cagri,
        hedef=hedef,
        konu="yukselen",
        baslik="Yükselen burç",
        kategori="bilgi",
        aciklama_govdesi=[
            "Yükselen, doğduğun anda doğu ufkunda yükselen burç. Hesaplamak için "
            "tarih, saat ve şehir yeterli; hesap Türkiye'nin eski yaz saati "
            "uygulamasını da hesaba katıyor.",
            "Doğum saatini bilmiyorsan kimlikteki saat işe yarıyor. Dakikası "
            "şaşarsa yükselen bir derece kayıyor, burç genelde aynı kalıyor.",
        ],
        etiket_burclari=[],
    )


def _dogum_haritasi(veri: dict, ctx: Baglam) -> Gonderi:
    hedef = hedef_sec("dogum_haritasi", veri)
    kurgu = Kurgu()

    ad, anahtar = _odak_burc(veri)
    kanca, kanca_cumlesi, soz = _kanca_kur(
        kurgu, "dogum_haritasi", ctx, {"ad": ad},
        gorsel="takimyildizi", rozet="DOĞUM HARİTASI",
        burclar=(anahtar,), vurgular=(ad,),
    )
    kurgu.anlat(
        "Haritanda on gezegen var ve güneş onlardan yalnızca biri.",
        tur=MERAK,
        gorsel="sayi",
        sayi="10",
        rozet="GEZEGEN",
        vurgular=("on",),
    )
    kurgu.anlat_ilk([soz], tur=SOZ, gorsel="enerji", rozet="BU VİDEODA")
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
        "Yani iki kişinin burcu aynı olabilir ama haritası aynı olamaz.",
        tur=DONUS,
        gorsel="enerji",
        rozet="ASIL FARK",
    )
    cagri, _ = _cagri_kur(kurgu, ctx, hedef, "dogum_haritasi", gorsel="cark", rozet="ASTROVA")

    return _gonderi(
        format_="dogum_haritasi",
        veri=veri,
        ctx=ctx,
        kurgu=kurgu,
        kanca=kanca,
        kanca_cumlesi=kanca_cumlesi,
        cagri=cagri,
        hedef=hedef,
        konu="natal",
        baslik="Doğum haritası",
        kategori="bilgi",
        aciklama_govdesi=[
            "Ücretsiz çıkan harita şunları gösteriyor: on gezegenin burcu ve evi, "
            "yükselenin, aralarındaki açılar ve element dengen.",
            "Okumayı bilmiyorsan da sorun değil — her yerleşimin ne anlama geldiği "
            "sayfada yazıyor. Gereken tek şey doğum tarihin, saatin ve şehrin.",
        ],
        etiket_burclari=[],
    )


# ── Yeni formatlar ──────────────────────────────────────────
#
# Dördü de sitenin verdiği veriyle kuruluyor: sitede yazmayan hiçbir
# astrolojik iddia eklenmiyor. Yeni olan, aynı veriyi izleyicinin farklı bir
# sebeple izlediği bir kurgu — biri kaydetmek, biri saymak, biri kendini
# tanımak, biri partnerini anlamak için duruyor.

# Sitenin kendi sayfalarında düzelttiği üç yaygın inanış. Her birinin
# "gerçek" tarafı, o konunun sitedeki sayfasında yazan şeyin aynısı.
MITLER = (
    {
        "anahtar": "yukselen",
        "mit": "Yükselen burç da doğum tarihinden hesaplanır.",
        "gercek": "Yükselen doğum saatinden çıkıyor ve her iki saatte bir değişiyor.",
        "neden": "Aynı gün doğan iki kişi, saatleri farklıysa dışarıdan bambaşka görünüyor.",
        "hedef": "yukselen",
    },
    {
        "anahtar": "gunes",
        "mit": "Güneş burcun kim olduğunu anlatır.",
        "gercek": "Güneş, haritandaki on gezegenden yalnızca biri.",
        "neden": "Ay neye ihtiyaç duyduğunu, Merkür nasıl anlattığını, Venüs nasıl sevdiğini gösteriyor.",
        "hedef": "dogum_haritasi",
    },
    {
        "anahtar": "uyum",
        "mit": "Uyum tablosundaki puan ilişkinin kaderini söyler.",
        "gercek": "O puan yalnızca iki güneş burcunu karşılaştırıyor.",
        "neden": "Aynı puanı alan iki çiftin ilişkisi aynı değil; Ay, Venüs ve Mars ikinizde de başka burçlarda.",
        "hedef": "iliski_dinamigi",
    },
)


# Konuya bağlı kancalar hangi miti öne çıkarıyor (MITLER içindeki sıra).
KANCA_MITI = {"mit-sasirtan": 0, "mit-soru": 2, "mit-sorun": 1}


def _mit_vs_gercek(veri: dict, ctx: Baglam) -> Gonderi:
    """Mit / gerçek: kaydedilmek için kurulmuş format.

    Hedef, öne çıkan mite göre değişiyor — yükseleni düzelten bir video
    doğum haritası sayfasına gönderirse izleyici merak ettiği şeyi orada
    bulamıyor ve geri dönmüyor. §13'ün en somut hâli bu format.
    """
    kurgu = Kurgu()
    ad, anahtar = _odak_burc(veri)
    kanca, kanca_cumlesi, soz = _kanca_kur(
        kurgu, "mit_vs_gercek", ctx, {"ad": ad},
        gorsel="takimyildizi", rozet="MİT / GERÇEK",
        burclar=(anahtar,), vurgular=(ad,),
    )
    # Öne çıkan mit kancaya bağlı: yükseleni düzelten bir kancadan sonra güneş
    # burcunu anlatmak, ilk cümlede verilen sözü tutmamak olurdu. Kancası
    # konuya bağlı olmayanlarda tarih karar veriyor.
    onde = MITLER[KANCA_MITI.get(kanca.kimlik, ctx.tohum % len(MITLER))]
    digerleri = [m for m in MITLER if m["anahtar"] != onde["anahtar"]]
    hedef = hedef_sec(onde["hedef"], veri)
    kurgu.anlat_ilk([soz], tur=SOZ, gorsel="cark", rozet="BU VİDEODA")
    kurgu.anlat(
        f"Birinci inanış: {kucult(onde['mit'][0]) + onde['mit'][1:]}",
        tur=BILGI,
        gorsel="enerji",
        rozet="MİT 1",
    )
    kurgu.anlat(onde["gercek"], tur=BILGI, gorsel="takimyildizi", rozet="GERÇEK")
    kurgu.anlat(onde["neden"], tur=ACIKLAMA, gorsel="cark", rozet="NEDEN")
    ikinci = digerleri[0]
    kurgu.anlat(
        f"İkincisi: {kucult(ikinci['mit'][0]) + ikinci['mit'][1:]} Aslında {kucult(ikinci['gercek'][0]) + ikinci['gercek'][1:]}",
        tur=DONUS,
        gorsel="enerji",
        rozet="MİT 2",
    )
    kurgu.anlat(
        "İkisini de bildiğini sandığın şey, aslında bir kişiye değil on iki gruba yazılmış.",
        tur=SONUC,
        gorsel="takimyildizi",
        rozet="SENDE",
    )
    cagri, _ = _cagri_kur(kurgu, ctx, hedef, "mit_vs_gercek", gorsel="cark", rozet="ASTROVA")

    return _gonderi(
        format_="mit_vs_gercek",
        veri=veri,
        ctx=ctx,
        kurgu=kurgu,
        kanca=kanca,
        kanca_cumlesi=kanca_cumlesi,
        cagri=cagri,
        hedef=hedef,
        konu=f"mit:{onde['anahtar']}",
        baslik=f"Mit ve gerçek: {onde['anahtar']}",
        kategori="bilgi",
        aciklama_govdesi=[
            "Bu üç inanış aynı yerden çıkıyor: astrolojinin herkese görünen tek "
            "parçası güneş burcu ve o parça haritanın onda biri.",
            "Kalan dokuzu doğum tarihin, saatin ve şehrinle hesaplanıyor — "
            "sitede ücretsiz duruyor.",
        ],
        etiket_burclari=[],
    )


def _mini_test(veri: dict, ctx: Baglam) -> Gonderi:
    """Mini test: izleyicinin sayarak katıldığı format.

    Maddeler sitenin karakter özetinden ayrılıyor, yeniden yazılmıyor. Testin
    dönüşü kasıtlı olarak ürüne bağlanıyor: üç maddeden hiçbiri tutmadıysa
    bunun sebebi burcun yanlış olması değil, insanların gördüğü yüzün yükselen
    olması — ve yükselen hesaplanabilir bir şey.
    """
    odak = veri["focus"]
    burc = _burc(veri, odak["sign"]) or veri["signs"][0]
    ad = burc["nameTr"]
    anahtar = burc["sign"]
    maddeler = _ozellikler(burc.get("traitSummary", ""), ad)[:3]
    # Sitenin özeti iki anahtar kelime ve bir davranış cümlesi veriyor
    # ("istikrar, güven ve konforu önemser…"). Üçü birden çıkmıyorsa test
    # kurulamıyor ve format atlanıyor — yarım bir test, testsiz videodan kötü.
    if len(maddeler) < 3 or len(maddeler[-1]) < 18:
        raise ValueError("mini_test için yeterli madde yok")

    hedef = hedef_sec("mini_test", veri)
    kurgu = Kurgu()
    kanca, kanca_cumlesi, soz = _kanca_kur(
        kurgu, "mini_test", ctx, {"ad": ad},
        gorsel="tek", burclar=(anahtar,), vurgular=(ad,),
    )
    kurgu.anlat_ilk([soz], tur=SOZ, gorsel="element", burclar=(anahtar,), rozet="BU VİDEODA")

    sayilar = ("Birincisi", "İkincisi", "Üçüncüsü")
    for sira, madde in enumerate(maddeler):
        # Site özeti çoğu burçta "anahtar, anahtar ve davranış" biçiminde
        # geliyor. Tek kelimelik bir madde "Birincisi: hedef." diye okunduğunda
        # yarım cümle gibi duruyor; kelime olduğu söylendiğinde tamamlanıyor.
        kalip = f"{sayilar[sira]}, tek kelime: {madde}." if " " not in madde else f"{sayilar[sira]}: {madde}."
        kurgu.anlat(
            kalip,
            tur=BILGI,
            gorsel="tek" if sira % 2 == 0 else "enerji",
            burclar=(anahtar,),
            rozet=f"{sira + 1}. MADDE",
            sayi=str(sira + 1),
        )

    kurgu.anlat(
        "Üçü de sende yoksa burcun yanlış değil; insanların gördüğü yüz yükselenin.",
        tur=DONUS,
        gorsel="takimyildizi",
        rozet="AMA",
    )
    kurgu.anlat(
        "Yükselen doğum saatinden çıkıyor ve güneş burcundan bağımsız.",
        tur=SONUC,
        gorsel="cark",
        rozet="SENDE",
    )
    cagri, _ = _cagri_kur(kurgu, ctx, hedef, "mini_test",
                          gorsel="enerji", burclar=(anahtar,), rozet="ASTROVA")

    return _gonderi(
        format_="mini_test",
        veri=veri,
        ctx=ctx,
        kurgu=kurgu,
        kanca=kanca,
        kanca_cumlesi=kanca_cumlesi,
        cagri=cagri,
        hedef=hedef,
        konu=f"test:{anahtar}",
        baslik=f"{ad} testi",
        kategori="gunluk",
        aciklama_govdesi=[
            "Kaçı çıktı? Üçü de tutmadıysa listede hata yok: bu maddeler güneş "
            "burcunu anlatıyor, insanların sende ilk gördüğü şeyi değil.",
            "İlk görülen şey yükselenin ve doğum saatinden çıkıyor. İki saatte bir "
            "değiştiği için aynı gün doğan iki kişide bile farklı olabiliyor.",
        ],
        etiket_burclari=[ad],
    )


def _element_karsilastirma(veri: dict, ctx: Baglam) -> Gonderi:
    """İki burcu elementleri üzerinden karşılaştıran, kaydedilmelik format."""
    cift = veri["pair"]
    a_key, b_key = cift["a"], cift["b"]
    a, b = cift["aNameTr"], cift["bNameTr"]
    a_el, b_el = _element(veri, a_key), _element(veri, b_key)

    # İki burç aynı elementtense karşılaştırma yapacak bir şey kalmıyor:
    # farklı elementten ilk burç ikinciyle değiştiriliyor.
    if a_el and a_el == b_el:
        for aday in veri["signs"]:
            if (aday.get("element") or "").lower() != a_el:
                b_key, b = aday["sign"], aday["nameTr"]
                b_el = (aday.get("element") or "").lower()
                break

    a_trait = _burc(veri, a_key).get("traitSummary", "")
    b_trait = _burc(veri, b_key).get("traitSummary", "")
    ikili = (a_key, b_key)
    hedef = hedef_sec("element_karsilastirma", veri)

    kurgu = Kurgu()
    kanca, kanca_cumlesi, soz = _kanca_kur(
        kurgu, "element_karsilastirma", ctx,
        {"a": a, "b": b, "element": a_el.capitalize(), "element_b": b_el.capitalize()},
        gorsel="element", burclar=ikili, vurgular=(a, b),
    )
    kurgu.anlat_ilk([soz], tur=SOZ, gorsel="ikili", burclar=ikili, rozet="BU VİDEODA")
    kurgu.veri([a_trait], sinir=130, tur=BILGI, gorsel="tek", burclar=(a_key,),
               rozet=a.upper(), vurgular=(a,))
    kurgu.veri([b_trait], sinir=130, tur=BILGI, gorsel="tek", burclar=(b_key,),
               rozet=b.upper(), vurgular=(b,))
    a_fiil = ELEMENT_FIILI.get(a_el, "kendi hızında")
    b_fiil = ELEMENT_FIILI.get(b_el, "kendi hızında")
    # Kanca zaten elementleri saymış olabiliyor; o durumda bu cümle yeni bir
    # şey söylemiyor ve süzgeç düşürüyor. İkinci kalıp farkı hız üzerinden
    # anlatıyor ve elementleri tekrar saymıyor.
    kurgu.anlat_ilk(
        [
            f"Fark hızda: {a_el} {a_fiil}, {b_el} {b_fiil} ilerliyor.",
            f"İkisi de aynı yere gidiyor; biri {a_fiil}, öteki {b_fiil}.",
        ],
        tur=ACIKLAMA,
        gorsel="element",
        burclar=ikili,
        rozet="FARK",
    )
    kurgu.anlat(
        "Element ne istediğini söylüyor; nasıl istediğini Ay ve Venüs söylüyor.",
        tur=DONUS,
        gorsel="takimyildizi",
        burclar=ikili,
        rozet="ASIL MESELE",
    )
    cagri, _ = _cagri_kur(kurgu, ctx, hedef, "element_karsilastirma",
                          gorsel="ikili", burclar=ikili, rozet="ASTROVA")

    return _gonderi(
        format_="element_karsilastirma",
        veri=veri,
        ctx=ctx,
        kurgu=kurgu,
        kanca=kanca,
        kanca_cumlesi=kanca_cumlesi,
        cagri=cagri,
        hedef=hedef,
        konu=f"element:{a_key}-{b_key}",
        baslik=f"{a} ve {b}: element farkı",
        kategori="iliski",
        aciklama_govdesi=[
            "On iki burç dört elemente ayrılıyor: ateş, toprak, hava, su. Aynı "
            "elementten iki burç aynı şeyi ister, farklı elementten ikisi aynı şeyi "
            "farklı hızda ister.",
            f"{a} ve {b} sayfasında bu farkın ilişkide nereye denk düştüğü yazıyor.",
            "Elementini bilmek burcu bilmekten daha çok işe yarıyor: aynı "
            "elementten burçlar birbirini anlatmadan anlıyor.",
        ],
        etiket_burclari=[a, b],
    )


def _iliski_dinamigi(veri: dict, ctx: Baglam) -> Gonderi:
    """İlişki dinamiği: uyum puanı değil, ilişkinin içindeki tek bir dinamik.

    `burc_uyumu` puanı anlatıyor; bu format puanı hiç söylemiyor ve sitenin
    analiz bölümlerinden birine odaklanıyor. İkisi aynı çifti anlatsa da aynı
    videoyu üretmiyorlar.
    """
    cift = veri["pair"]
    a, b = cift["aNameTr"], cift["bNameTr"]
    ikili = (cift["a"], cift["b"])
    bolumler = [x for x in cift.get("sections", []) if x.get("body")]
    if not bolumler:
        raise ValueError("iliski_dinamigi için analiz bölümü yok")
    bolum = bolumler[ctx.tohum % len(bolumler)]
    diger_basliklar = [
        kucult(x["heading"]) for x in bolumler if x["heading"] != bolum["heading"]
    ]
    hedef = hedef_sec("iliski_dinamigi", veri)

    kurgu = Kurgu()
    kanca, kanca_cumlesi, soz = _kanca_kur(
        kurgu, "iliski_dinamigi", ctx, {"a": a, "b": b},
        gorsel="ikili", burclar=ikili, vurgular=(a, b),
    )
    kurgu.anlat_ilk([soz], tur=SOZ, gorsel="element", burclar=ikili, rozet="BU VİDEODA")
    kurgu.anlat(
        f"Analizin {kucult(bolum['heading'])} bölümü tam olarak bunu anlatıyor.",
        tur=MERAK,
        gorsel="enerji",
        burclar=ikili,
        rozet=bolum["heading"].upper()[:18],
    )
    kurgu.veri([bolum["body"]], sinir=140, tur=BILGI, gorsel="ikili", burclar=ikili,
               rozet="ANALİZ")
    kurgu.veri(
        [x["body"] for x in bolumler if x is not bolum],
        sinir=130,
        tur=ACIKLAMA,
        gorsel="tek",
        burclar=(ikili[0],),
        rozet="DEVAMI",
    )
    kurgu.anlat(
        "Bu karşılaştırma iki güneş burcuna bakıyor; ilişki raporu iki haritaya bakıyor.",
        tur=DONUS,
        gorsel="takimyildizi",
        burclar=ikili,
        rozet="ASIL MESELE",
    )
    cagri, _ = _cagri_kur(kurgu, ctx, hedef, "iliski_dinamigi",
                          gorsel="ikili", burclar=ikili, rozet="ASTROVA")

    return _gonderi(
        format_="iliski_dinamigi",
        veri=veri,
        ctx=ctx,
        kurgu=kurgu,
        kanca=kanca,
        kanca_cumlesi=kanca_cumlesi,
        cagri=cagri,
        hedef=hedef,
        konu=f"dinamik:{ikili[0]}-{ikili[1]}:{bolum['heading']}",
        baslik=f"{a} ve {b}: {bolum['heading']}",
        kategori="iliski",
        aciklama_govdesi=[
            f"{a} + {b} sayfasında {kucult(bolum['heading'])} dışında "
            + ", ".join(diger_basliklar[:3])
            + " başlıkları da var.",
            "Hepsi iki güneş burcunu karşılaştırıyor. İlişki raporu ise iki doğum "
            "haritasını yan yana koyuyor: Ay, Venüs ve Mars dâhil.",
        ],
        etiket_burclari=[a, b],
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


# ── Açıklama ────────────────────────────────────────────────
#
# §8: açıklama videonun kelimesi kelimesine tekrarı olmasın.
#
# Önceki hâlde ilk satır videodaki kancanın aynısıydı ve gövde videoda
# söylenenin yazılı hâliydi. Sessiz izleyen için işe yarıyordu ama sesi açık
# izleyen için ikinci kez aynı şeyi okumak demekti — ve Instagram açıklamanın
# yalnızca ilk satırını gösterdiği için o ilk satır, zaten izlenmiş bir
# cümleyi tekrar ediyordu.
#
# Şimdi açıklamanın kendi işi var: videonun bıraktığı yerden devam etmek,
# ürünün neden işe yaradığını söylemek ve ikinci bir eylem istemek. Videoda
# yorum istendiyse açıklamada istenmiyor; videoda siteye gönderildiyse
# açıklama kaydetmeyi istiyor. İki yerden aynı şeyi istemek, ikisini de
# zayıflatıyor.

# Açıklamanın ilk satırı — Instagram'ın "devamı" düğmesine basılmasını
# sağlayan tek satır. Üç ayrı yaklaşım ve hangisinin işe yaradığı ölçülüyor.
ACIKLAMA_VARYANTLARI = ("baglam", "merak", "fayda")

_ILK_SATIR = {
    "baglam": "{ozet}",
    "merak": "Videoda söylemediğim kısım şurada 👇",
    "fayda": "{fayda}",
}

_KAYDET_SEBEPLERI = (
    "Kaydet: bir dahaki sefere aramak zorunda kalmazsın.",
    "Aklında kalsın diye kaydetmen yeterli.",
    "Bu videoyu, aynı şeyi merak eden birine gönder.",
)

_YORUM_SORULARI = (
    "Sen hangi burçsun? Yoruma yaz.",
    "Sende nasıl? Yorumlara bekliyorum.",
    "Katılıyor musun? Yoruma yaz.",
)


def aciklama_kur(
    *,
    kanca: str,
    govde: list[str],
    sahneler: list[str],
    hedef: Hedef,
    amac: str,
    varyant: str,
    format_: str,
    tohum: int,
    cagri_turu: str,
) -> str:
    """Açıklamayı kurar — videonun tekrarı değil, devamı olarak.

    Sıra bilinçli ve her satırın bir işi var:

      1. **İlk satır** — Instagram yalnızca bunu gösteriyor; "devamı"na
         basılmasını sağlayan tek şey o satır.
      2. **Gövde** — videoda söylenmeyen bağlam ve ürünün neden işe yaradığı.
      3. **İkinci eylem** — videoda istenmeyen olan. Videoda yorum istendiyse
         burada kaydetme, videoda siteye gönderildiyse burada yorum.
      4. **Adres** — en sonda ve UTM'siz. Instagram'da açıklamadaki bağlantı
         tıklanabilir değil; buraya konan otuz karakterlik sorgu dizesini
         kimse elle yazmıyor, yalnızca satırı okunmaz yapıyor.
    """
    # Videoda söylenmiş bir paragraf açıklamadan düşüyor. Gövde metinleri elle
    # yazılıyor ve zaten farklı olmaları hedefleniyor; bu, gözden kaçanı
    # yakalayan ikinci ağ. Hepsi düşerse ilki kalıyor — yalnızca bağlantıdan
    # ibaret bir açıklama, tekrar eden bir paragraftan kötü.
    suzgec = TekrarSuzgeci()
    for cumle in sahneler:
        suzgec.kaydet(cumle)
    taze = [p for p in govde if p and not suzgec.tekrar_mi(p)]
    if not taze and govde:
        taze = [govde[0]]
    govde = taze

    ozet = govde[0] if govde else kanca
    fayda = f"Astrova'da {hedef.tanim or hedef.eylem} ücretsiz."
    ilk = _ILK_SATIR.get(varyant, _ILK_SATIR["baglam"]).format(ozet=ozet, fayda=fayda)

    paragraflar = [ilk.strip()]
    for parca in govde:
        parca = (parca or "").strip()
        # İlk satır gövdenin ilkini kullandıysa aynı paragraf iki kez yazılmaz.
        if parca and parca != ilk.strip():
            paragraflar.append(parca)

    if cagri_turu == "yorum":
        paragraflar.append(_KAYDET_SEBEPLERI[tohum % len(_KAYDET_SEBEPLERI)])
    else:
        paragraflar.append(_YORUM_SORULARI[tohum % len(_YORUM_SORULARI)])
        paragraflar.append(_KAYDET_SEBEPLERI[(tohum + 1) % len(_KAYDET_SEBEPLERI)])

    paragraflar.append(f"→ {hedef.yazili} — {hedef.tanim}")
    return "\n\n".join(p for p in paragraflar if p)


# ── Kayıt ───────────────────────────────────────────────────

URETICILER = {
    "gunun_burclari": _gunun_burclari,
    "burc_uyumu": _burc_uyumu,
    "yukselen": _yukselen,
    "tek_burc": _tek_burc,
    "dogum_haritasi": _dogum_haritasi,
    "mit_vs_gercek": _mit_vs_gercek,
    "mini_test": _mini_test,
    "element_karsilastirma": _element_karsilastirma,
    "iliski_dinamigi": _iliski_dinamigi,
}

# Formatın taşıdığı amaç ve alabileceği diğer amaçlar. İlki varsayılan.
#
# Bir format tek bir amaca kilitlenmiyor: `tek_burc` erişim için de
# kurulabiliyor, etkileşim için de — değişen şey çağrı ve açıklama. Böylece
# dokuz format ile üç amaç öbeği arasında her gün doldurulabilir bir eşleşme
# kalıyor.
FORMAT_AMACLARI: dict[str, tuple[str, ...]] = {
    "gunun_burclari": (ERISIM, ETKILESIM),
    "burc_uyumu": (ETKILESIM, ERISIM, DONUSUM),
    "yukselen": (TRAFIK, DONUSUM),
    "tek_burc": (ERISIM, ETKILESIM),
    "dogum_haritasi": (DONUSUM, TRAFIK),
    "mit_vs_gercek": (KAYDETME, TRAFIK),
    "mini_test": (ETKILESIM, PAYLASIM),
    "element_karsilastirma": (PAYLASIM, KAYDETME),
    "iliski_dinamigi": (DONUSUM, ETKILESIM),
}

# Günlük plana girebilen formatlar.
#
# Dokuz formatın tamamı çalışır durumda ve `--format` ile elle hâlâ
# üretilebiliyor. Plana girenler ise bu küme, ve küme ölçümle daraltıldı.
#
# 31 ölçülmüş videonun format başına medyan izlenmesi:
#
#     tek_burc               1982   (n=3)   ✓
#     burc_uyumu             1940   (n=4)   ✓
#     iliski_dinamigi        1594   (n=5)   ✓
#     element_karsilastirma  1562   (n=3)   ✓
#     mini_test              1201   (n=6)   ✓
#     gunun_burclari         1011   (n=3)   ✓
#     ----------------------------------------
#     mit_vs_gercek           232   (n=4)   ✗
#     yukselen                206   (n=2)   ✗
#     dogum_haritasi          191   (n=1)   ✗
#
# Aradaki boşluk bir dalgalanma değil: üstteki altının en kötüsü, alttaki
# üçün en iyisinin dört katı. İki küme hiç çakışmıyor.
#
# Ayrım formatın adında değil, konusunun kime ait olduğunda. Üstteki altı
# format hep **birine** ait bir şey anlatıyor — bir burcun günü, bir çiftin
# uyumu, iki elementin çarpışması. Alttaki üçü astrolojinin kendisini
# anlatıyor: "yükselen nedir", "doğum haritası nedir", "şu inanış yanlış".
# İzleyici kendini aramaya geliyor, ders dinlemeye değil. Aynı veride
# kanca kategorisi hiçbir ayrım üretmedi — ayrımı üreten şey bu.
#
# Ürünün anlatılmasından vazgeçilmiyor, anlatıldığı yer değişiyor. Emekli
# edilen üç format `/dogum-haritasi` ve `/yukselen-burc-hesaplama`
# sayfalarına gönderiyordu ve ikisine birlikte medyan 200 izlenmeden trafik
# taşıyorlardı. O iş artık izlenen formatların indiği sayfalarda duran
# köprüye ait (`components/public/report-cta.tsx` — sitedeki her içerik
# sayfası ücretsiz hesaplayıcıya bir adımda çıkıyor). 1982 izlenen bir
# videonun indiği sayfadaki köprü, 191 izlenen bir videodan daha çok kişiye
# ulaşıyor.
#
# Buraya bir format geri eklenecekse ölçüyle eklenmeli: elle `--format` ile
# birkaç kez üretilip `--performans` defterine girdikten sonra.
ROTASYON = (
    "tek_burc",
    "burc_uyumu",
    "iliski_dinamigi",
    "element_karsilastirma",
    "mini_test",
    "gunun_burclari",
)

# Günün üç paylaşımı bu sıradan seçiliyor (eski davranış; `--kaydir` ve
# sitenin `format` alanı hâlâ buradan okunuyor). Günlük planlayıcı artık
# `plan.py` içinde ve performansa bakıyor; bu liste geriye dönük uyum ve
# elle üretim için duruyor.
SIRA = ["gunun_burclari", "burc_uyumu", "tek_burc", "iliski_dinamigi", "element_karsilastirma"]


def gunun_gonderisi(
    veri: dict,
    format_zorla: str | None = None,
    kaydir: int = 0,
    ctx: Baglam | None = None,
) -> Gonderi:
    """Günün formatını siteden okur; istenirse zorlanır ya da sırada kaydırılır.

    `ctx` verilmezse eski davranış korunuyor: tarihten türeyen tohum, orta
    uzunluk, formatın varsayılan amacı. Böylece `--format` ile elle üretim
    planlayıcıya bağımlı olmuyor.
    """
    secim = format_zorla or veri.get("format") or "gunun_burclari"
    if not format_zorla and kaydir:
        yer = SIRA.index(secim) if secim in SIRA else 0
        secim = SIRA[(yer + kaydir) % len(SIRA)]
    if secim not in URETICILER:
        secim = "gunun_burclari"

    if ctx is None:
        ctx = Baglam(
            tarih=veri["date"],
            tohum=gun_sayisi(veri["date"]),
            amac=FORMAT_AMACLARI.get(secim, (ERISIM,))[0],
        )

    gonderi = URETICILER[secim](veri, ctx)
    gonderi.sahne_metinleri = [s.konusma for s in gonderi.sahneler]
    return gonderi
