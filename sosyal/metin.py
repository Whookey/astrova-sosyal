"""Metin hijyeni: tekrarı ayıklamak ve konuşmaya nefes aldırmak.

İki iş yapıyor, ikisi de aynı sebeple burada: sahnelerin metni siteden geliyor
ve site aynı bilgiyi birden fazla yerde farklı cümlelerle anlatıyor. Sahneler
arka arkaya dizilince bu tekrar oluyor.

**Tekrar süzgeci.** Gerçek örnek — 28 Ağustos'un uyum videosu:

    ÖZET       : "Başak ve Aslan arasındaki ilişki 68 puanlık bir uyum tablosu
                  çiziyor. Ateş hızlanmak, toprak sağlamlaştırmak ister."
    GENEL UYUM : "Ateş hızlanmak, toprak sağlamlaştırmak ister."

Aynı cümle iki sahnede, üstelik ikincisinin tamamı. İzleyici bunu fark ediyor
ve fark ettiği an videonun kendiliğinden üretildiğini de anlıyor. Süzgeç bir
cümlenin daha önce söylenip söylenmediğine kelime köklerinden bakıyor —
birebir aynı olması gerekmiyor: "Tablolar 68 diyor" ile "68 puanlık bir uyum
tablosu çiziyor" da aynı şeyi söylüyor.

Ölçü, **aday cümlenin** ne kadarının daha önce geçtiği; ortak kelime sayısı
değil. Sebebi yön: uzun bir cümlenin içinde kısa bir cümlenin geçmesi kısayı
gereksiz yapar, uzunu değil. Bu yüzden önce söylenen kalıyor, sonra gelen
düşüyor.

**Duraksama.** Metne SSML etiketi eklenmiyor — bir zamanlar ekleniyordu ve
ElevenLabs onları okuyordu. Ayrıntı `duraklama_ekle` içinde. Modelin
kabul ettiği tek SSML etiketi `<break>`; `<emphasis>` ve `<prosody>` bu uçta
yok sayılıyor. Vurgu da zaten es ile yapılıyor: bir kelimeden hemen önce gelen
kısa sessizlik, o kelimeyi yükseltmenin insan konuşmasındaki karşılığı. Cümle
sonlarındaki es ise sahnenin değiştiğini duyurmak için — es'siz okunan beş
cümle tek bir uzun cümle gibi duyuluyor.
"""
from __future__ import annotations

import re

# ── Türkçe küçük harf ───────────────────────────────────────
# "I".lower() Python'da "i" veriyor, Türkçede "ı" olmalı; "İ".lower() ise
# ayrı bir birleşik nokta bırakıyor. Kök karşılaştırması bu ikisinde
# yanılırsa "İlişki" ile "ilişki" farklı kelime sayılıyor.
_BUYUK = str.maketrans({"I": "ı", "İ": "i"})


def kucult(metin: str) -> str:
    return metin.translate(_BUYUK).lower()


# Anlam taşımayan kelimeler benzerlik ölçülürken sayılmıyor: iki cümlenin
# ortak "ve, bir, için"leri olması onları benzer yapmıyor.
SESSIZ_KELIMELER = {
    "ve", "ile", "bir", "bu", "şu", "o", "da", "de", "ki", "mi", "mı", "mu", "mü",
    "için", "ama", "ancak", "fakat", "çünkü", "yani", "gibi", "kadar", "daha",
    "en", "çok", "az", "her", "hiç", "ise", "ya", "veya", "hem", "sonra", "önce",
    "var", "yok", "olan", "olur", "oldu", "diye", "göre", "değil", "ne", "senin",
}

# Kelimeyi köküne indirir. Türkçe eklemeli bir dil: "tablolar / tablosu",
# "uyum / uyumlu" aynı şeyi söylüyor. Gerçek bir çözümleyici yerine ilk dört
# harf yetiyor — tekrar aramak için fazlası gerekmiyor, yanlış eşleşmesi de
# bir cümlenin düşmesi demek, veri kaybı değil.
_KOK_UZUNLUK = 4
_NOKTALAMA = re.compile(r"[^\w\s]", re.UNICODE)


def _koku(kelime: str) -> str:
    kelime = _NOKTALAMA.sub("", kucult(kelime))
    if len(kelime) <= _KOK_UZUNLUK:
        return kelime
    return kelime[:_KOK_UZUNLUK]


def imza(cumle: str) -> set[str]:
    """Cümlenin kimliği: anlam taşıyan kelimelerin kökleri."""
    kokler: set[str] = set()
    for kelime in cumle.split():
        temiz = _NOKTALAMA.sub("", kucult(kelime))
        if not temiz or temiz in SESSIZ_KELIMELER:
            continue
        kokler.add(_koku(temiz))
    return kokler


# Cümle sonu: nokta, ünlem, soru, üç nokta. Kısaltma noktası ("vb.") bu
# metinlerde geçmiyor, o yüzden ayrıca korunmuyor.
_CUMLE = re.compile(r"[^.!?…]+[.!?…]*", re.UNICODE)


def cumlelere_bol(metin: str) -> list[str]:
    metin = " ".join(metin.split())
    return [parca.strip() for parca in _CUMLE.findall(metin) if parca.strip()]


class TekrarSuzgeci:
    """Bir videonun içinde aynı şeyin iki kez söylenmesini engeller.

    Her gönderi için yenisi kuruluyor: dünkü videoda geçen bir cümlenin bugün
    tekrar geçmesinde sakınca yok, aynı videoda geçmesinde var.
    """

    # 0.66: aday cümlenin köklerinin üçte ikisi daha önce geçtiyse tekrar
    # sayılıyor. Daha yükseği yalnızca birebir kopyaları yakalıyor ve
    # "Tablolar 68 diyor" / "68 puanlık uyum tablosu" çiftini kaçırıyor;
    # daha düşüğü aynı konudan söz eden farklı cümleleri de siliyor.
    def __init__(self, esik: float = 0.66) -> None:
        self.esik = esik
        self._imzalar: list[set[str]] = []
        self._tumu: set[str] = set()
        self._birebir: set[str] = set()
        self.atilanlar: list[str] = []

    # -- hafıza --------------------------------------------------
    def kaydet(self, metin: str) -> str:
        """Süzmeden hafızaya alır.

        Hook ve kapanış çağrısı buradan geçiyor: onlar süzülmüyor ama sonraki
        sahnelerin onları tekrar etmemesi gerekiyor.
        """
        for cumle in cumlelere_bol(metin):
            self._ekle(cumle)
        return metin

    def _ekle(self, cumle: str) -> None:
        kokler = imza(cumle)
        if kokler:
            self._birebir.add(" ".join(sorted(kokler)))
        self._imzalar.append(kokler)
        self._tumu |= kokler

    # -- sorgu ---------------------------------------------------
    def tekrar_mi(self, cumle: str) -> bool:
        kokler = imza(cumle)
        if not kokler:
            # Yalnızca bağlaçtan oluşan bir cümlenin söyleyecek bir şeyi yok.
            return True
        if " ".join(sorted(kokler)) in self._birebir:
            return True
        # Üç kökten kısa cümlelerde oran güvenilir değil: "Link profilde." iki
        # kök taşıyor ve rastgele bir cümleyle kolayca örtüşüyor. Onlar
        # yalnızca birebir eşleşmede tekrar sayılıyor — üstteki kontrol.
        if len(kokler) < 3:
            return False
        for onceki in self._imzalar:
            if onceki and len(kokler & onceki) / len(kokler) >= self.esik:
                return True

        # Tek bir cümleye değil, o ana kadar söylenenlerin tamamına bakan
        # ikinci ölçü. Dağılmış tekrarı yakalıyor: "Tablolar 68 diyor" bir
        # sahnede, "Başak ve Aslan uyumlu mu" başka bir sahnede geçtiyse,
        # "Başak ve Aslan arasındaki ilişki 68 puanlık bir uyum tablosu
        # çiziyor" cümlesinin söyleyecek yeni bir şeyi kalmıyor.
        #
        # Yalnızca uzun cümlelere uygulanıyor: kısa bir cümlenin üç dört kökü
        # birikmiş havuzla rastgele örtüşebiliyor ve suçsuz cümleler düşerdi.
        if len(kokler) >= 6 and len(kokler & self._tumu) / len(kokler) >= self.esik:
            return True

        # Sayı tekrarı ayrı ele alınıyor. Bir videoda aynı sayının iki kez
        # geçmesi ("yüz üzerinden 63 veriyor" … "63 puanlık bir tablo
        # çiziyor") izleyicinin en çabuk fark ettiği tekrar; sayı zaten
        # aklında kalan tek veri. Sayı daha önce söylendiyse, cümlenin geri
        # kalanının yarısı da biliniyorsa yeni bir şey söylemiyor demektir.
        sayilar = {k for k in kokler if k.isdigit()}
        if sayilar & self._tumu and len(kokler) >= 4:
            if len(kokler & self._tumu) / len(kokler) >= 0.50:
                return True
        return False

    def suz(self, metin: str) -> str:
        """Daha önce söylenmiş cümleleri atar, kalanı hafızaya alır.

        Hepsi tekrarsa boş dize dönüyor — çağıran taraf o sahneyi ya başka bir
        kaynakla dolduruyor ya da tamamen atlıyor. Yarım bir sahne göstermek
        yerine hiç göstermemek doğru: video kısalıyor, kısa video Reels'te
        zaten avantaj.
        """
        kalan: list[str] = []
        for cumle in cumlelere_bol(metin):
            if self.tekrar_mi(cumle):
                self.atilanlar.append(cumle)
                continue
            kalan.append(cumle)
            self._ekle(cumle)
        return " ".join(kalan)

    def ilk_uygun(self, adaylar: list[str]) -> str:
        """Sıradaki ilk tekrar olmayan metni seçer ve hafızaya alır."""
        for aday in adaylar:
            temiz = self.suz(aday or "")
            if temiz:
                return temiz
        return ""


# ── SSML ────────────────────────────────────────────────────

# Cümlenin yönünü değiştiren kelimeler. Öncesindeki es, "şimdi tersini
# söyleyeceğim" demenin sesli hâli ve izleyiciyi cümlede tutuyor.
DONUS_KELIMELERI = ("ama", "ancak", "fakat", "çünkü", "yani", "oysa", "üstelik")

# Sahne başına en fazla üç duraksama. Cümle sayısı zaten dördü geçmiyor ve her
# cümle arasında duraksayan bir anlatım tekliyor.
EN_FAZLA_ES = 3

_ETIKET = re.compile(r"<[^>]*>")

# Başı kesilmiş etiket: `break time="0.18s" />` ya da yalnız `/>`.
_ETIKET_KIRINTISI = re.compile(
    r"(?:\bbreak\s+time\s*=\s*\"[^\"]*\"\s*)?/\s*>", re.IGNORECASE
)


def duraklama_ekle(metin: str, en_fazla: int = EN_FAZLA_ES) -> str:
    """Anlatıma duraksama kazandırır — etiketle değil, noktalamayla.

    Bir süre burada `<break time="0.30s" />` etiketleri üretiliyordu.
    ElevenLabs bunları SSML olarak işlemiyor: metin sanıp okuyor. Ses "on sekiz
    saniye" diyordu ve dönen hizalamada `break`, `time="0.18s"`, `/>` parçaları
    kelime olarak geliyordu; altyazı o hizalamadan üretildiği için ekranda da
    görünüyorlardı.

    Noktalama aynı işi yapıyor ve üç yerde birden doğru çalışıyor: ElevenLabs
    duraksıyor, edge-tts duraksıyor, ekranda da doğru görünüyor — üç nokta
    zaten bir duraklamanın yazılı hâli.

    Nereye konduğu değişmedi:

      · Dönüş kelimelerinden ("ama", "çünkü") önce — oradaki duraksama
        cümlenin geri kalanını vurguluyor.
      · Sorudan sonra soru işareti zaten duraksatıyor; ek yapılmıyor.

    İşaret, yeni bir kelime açmak yerine bir önceki kelimenin sonuna
    yapışıyor. Sebebi altyazı: ekrandaki kelimeler seslendirmenin hizalamasından
    çıkıyor ve araya giren ayrı bir simge orada tek başına bir "kelime" olarak
    belirirdi.
    """
    cumleler = cumlelere_bol(metin)
    if len(cumleler) < 2:
        return " ".join(metin.split())

    parcalar: list[str] = [cumleler[0]]
    kalan = en_fazla

    for cumle in cumleler[1:]:
        kelimeler = cumle.split()
        ilk = kucult(kelimeler[0].strip(",.!?…")) if kelimeler else ""
        onceki = parcalar[-1].rstrip()

        # Soru işareti kendi duraksamasını zaten taşıyor.
        if kalan > 0 and ilk in DONUS_KELIMELERI and not onceki.endswith(("?", "…")):
            parcalar[-1] = onceki[:-1] + "…" if onceki.endswith(".") else onceki + "…"
            kalan -= 1

        parcalar.append(cumle)

    return " ".join(parcalar)


# Kendisinden sonra virgül konulamayan kelimeler.
#
# Vurgu virgülü bir önceki kelimenin sonuna yazılıyor ve o kelime bir bağlaçsa
# ortaya Türkçede olmayan bir noktalama çıkıyor. Gerçekten yayımlanmış bir
# videonun altyazısında görülen hâli:
#
#     "Balık ve, Kova hakkında bakılan tek şey güneş burcu."
#
# Hata yalnızca yazıda kalmıyor: aynı metin seslendirmeye gidiyor ve virgül
# orada da duraksama olarak okunuyor -- "Balık ve ... Kova". İki burç adını
# bağlayan "ve" ikisini tek bir öbek yapıyor; araya duraksama koymak öbeği
# ortasından kesiyor.
#
# En çok izlenen formatların tamamı (burç uyumu, element karşılaştırma, ilişki
# dinamiği) cümlesinde iki burç adını "ve" ile bağlıyor, yani bu hata en çok
# izlenen videolarda görünüyordu.
_VIRGUL_ALMAYAN = frozenset(
    {"ve", "ile", "veya", "ya", "da", "de", "hem", "ne", "yahut", "ila"}
)


def vurgu_noktalamasi(metin: str, kelimeler: list[str]) -> str:
    """Vurgulanacak kelimeden önce çok kısa bir duraksama açar.

    İnsan konuşmasında vurgu böyle yapılıyor: kelimeden hemen önce susulur.
    Yazıdaki karşılığı virgül. Burç adları ve sayılar için kullanılıyor —
    videonun tuttuğu yer o kelime.

    En fazla iki tane: her vurgulanan cümle, hiçbiri vurgulanmamış demek.

    Bir önceki kelime bağlaçsa vurgu atlanıyor (bkz. `_VIRGUL_ALMAYAN`):
    "Koç ve, Aslan" hem yanlış yazım hem yanlış okuma.
    """
    if not kelimeler:
        return metin
    hedefler = {kucult(k) for k in kelimeler if k}
    cikti: list[str] = []
    kullanildi = 0
    for kelime in metin.split():
        cekirdek = kucult(kelime.strip(",.!?…:;"))
        if (
            cekirdek in hedefler
            and kullanildi < 2
            and cikti
            and not cikti[-1].endswith((",", ".", "…", "?", "!", ":"))
            and kucult(cikti[-1].strip(",.!?…:;")) not in _VIRGUL_ALMAYAN
        ):
            cikti[-1] = cikti[-1] + ","
            kullanildi += 1
        cikti.append(kelime)
    return " ".join(cikti)


def ssml_temizle(metin: str) -> str:
    """Etiket ve etiket kırıntılarını söker.

    Artık hiçbir yerde etiket üretilmiyor; bu işlev bir güvenlik ağı. İki şeyi
    birden temizliyor: tam etiketleri (`<break ... />`) ve başı kesilmiş
    kalıntıları (`break time="0.18s" />`). İkincisi gerçekten oldu —
    ElevenLabs metni normalleştirirken `<` işaretini düşürüyor ve geriye
    okunabilir bir metin parçası kalıyor.
    """
    temiz = _ETIKET.sub(" ", metin)
    temiz = _ETIKET_KIRINTISI.sub(" ", temiz)
    return " ".join(temiz.split())


# ── Seslendirme öncesi metin düzeltmesi ─────────────────────

# Kısaltmalar: seslendirme "dk" yazısını "dık" diye okuyor, "vb"yi harf harf
# söylüyor. Yazıda kısaltma kalmıyor çünkü altyazı da bu metinden çıkıyor.
KISALTMALAR = {
    "vb.": "ve benzeri",
    "vs.": "vesaire",
    "örn.": "örneğin",
    "dk": "dakika",
    "sn": "saniye",
}

# Yazım işaretleri: farklı tırnak ve tire biçimleri seslendirmede duraklama
# üretiyor ya da hiç okunmuyor. Hepsi tek bir biçime indiriliyor.
ISARETLER = {
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "—", "\u2014": "—", "\u00a0": " ", "...": "…",
}


def tts_hazirla(metin: str) -> str:
    """Seslendirmeye gitmeden önce metni temizler.

    Yapılanlar küçük ama hepsi duyuluyor: kısaltmalar açılıyor, tırnak ve
    tire biçimleri tekleştiriliyor, noktalama sonrası boşluk garanti altına
    alınıyor ve cümle noktalamayla bitiriliyor. Noktasız biten bir cümleyi
    seslendirme asılı bırakıyor — tonu düşmüyor ve sahne bitmemiş gibi
    duyuluyor.

    Sayılar rakam olarak bırakılıyor: hem ElevenLabs hem edge-tts Türkçe
    sayıları doğru okuyor, yazıya dökmek "63" yerine "altmış üç" yazan bir
    altyazı üretirdi ve ekranda rakam daha güçlü.
    """
    metin = " ".join(metin.split())
    for eski, yeni in ISARETLER.items():
        metin = metin.replace(eski, yeni)
    for eski, yeni in KISALTMALAR.items():
        metin = re.sub(rf"(?<![\w]){re.escape(eski)}(?![\w])", yeni, metin)
    # Yüzde işareti kendi kuralında: ardından sayı geldiği için genel
    # kısaltma kalıbına takılmıyor.
    metin = re.sub(r"%\s*(\d)", r"yüzde \1", metin)

    # Noktalamadan sonra boşluk: "gör.Sen" iki cümleyi tek kelimeye bağlıyor.
    metin = re.sub(r"([.!?…,;:])(?=[^\s\d])", r"\1 ", metin)
    metin = " ".join(metin.split())

    if metin and metin[-1] not in ".!?…":
        metin += "."
    return metin


# ── Senaryo denetimi ────────────────────────────────────────

# Videoda geçmemesi gereken kalıplar. Amaç tık tuzağını engellemek: "kimse
# bilmiyor", "şok" gibi cümleler kısa vadede tıklatıyor, uzun vadede hesabı
# güvenilmez yapıyor ve astrolojide zaten güven satılıyor.
TIK_TUZAKLARI = ("şok", "inanılmaz", "kimse bilmiyor", "bunu sakın", "asla yapma")

# ── Sade dil ────────────────────────────────────────────────
#
# Videolar astroloji bilenlere değil, akışta karşısına çıkan herkese
# anlatıyor. "Jüpiter etkisi genişleme ve iyimserlik getiriyor" cümlesi
# doğru ama bir şey söylemiyor: dinleyen kişi ne yapması gerektiğini
# anlamıyor ve anlamadığı için kaydırıyor.
#
# İki ayrı iş var ve karıştırılmamaları gerekiyor:
#
#   · `sadelestir` — güvenle değiştirilebilecek kalıpları değiştiriyor.
#     Liste bilerek kısa: anlamı kaydıran bir değişiklik, ağır bir
#     cümleden çok daha kötü.
#   · `agirlik` — kalanı ölçüyor. Birden fazla aday cümle varsa en sade
#     olan seçiliyor; hiçbiri sade değilse cümle yine de kullanılıyor,
#     çünkü sahnesiz bir video en kötüsü.

# Yerine konduğunda anlamı bozulmayan kalıplar.
SADE_KARSILIK = (
    ("etkisi altında", "etkisiyle"),
    ("etkisi ", "etkisi "),
    ("olumlu bir enerji", "iyi bir hava"),
    ("olumsuz bir enerji", "zorlayıcı bir hava"),
    ("iletişim alanında", "konuşurken"),
    ("kariyer alanında", "iş hayatında"),
    ("finansal konularda", "para konusunda"),
    ("duygusal anlamda", "duygularında"),
    ("sosyal çevrende", "arkadaş çevrende"),
    ("ilişkisel", "ilişkilerdeki"),
    ("bireysel", "kişisel"),
    ("motivasyonun", "isteğin"),
    ("potansiyelini", "gücünü"),
    ("perspektif", "bakış açısı"),
    ("konsantrasyon", "odaklanma"),
    ("inisiyatif almak", "ilk adımı atmak"),
    ("aksiyona geçmek", "harekete geçmek"),
    ("transformasyon", "değişim"),
    ("manifest etmek", "istediğini çekmek"),
    ("retrograd hareketi", "geri gidişi"),
)

# Sade sayılmayan kelimeler. Yasak değiller — bazısı konunun kendisi
# (Merkür, Venüs) ve onlarsız astroloji anlatılamıyor. Yalnızca bir
# cümlenin ne kadar ağır olduğunu ölçüyorlar.
AGIR_SOZCUKLER = (
    "retrograd", "efemeris", "sinastri", "transit", "progresyon",
    "kozmik", "frekans", "titreşim", "enerjisel", "arketip",
    "manifest", "afirmasyon", "çakra", "aura",
    "konjonksiyon", "kare açı", "trigon", "opozisyon", "sekstil",
    "yörüngesel", "dekanat", "efemerid",
)


def _bas_harfi_buyut(metin: str) -> str:
    """İlk harfi büyütür — Türkçe 'i' harfini de doğru çevirerek."""
    if not metin:
        return metin
    ilk = metin[0]
    buyuk = "İ" if ilk == "i" else ("I" if ilk == "ı" else ilk.upper())
    return buyuk + metin[1:]


def sadelestir(metin: str) -> str:
    """Güvenle değiştirilebilecek ağır kalıpları sadeleştirir.

    Değişim cümlenin başına denk geldiğinde büyük harf kayboluyordu
    ("Kariyer alanında…" → "iş hayatında…"); cümle küçük harfle başlayınca
    altyazıda gözle görülür şekilde bozuk duruyor.
    """
    cikti = metin
    for agir, sade in SADE_KARSILIK:
        if agir == sade:
            continue
        kucuk = kucult(cikti)
        yer = kucuk.find(agir)
        while yer != -1:
            cikti = cikti[:yer] + sade + cikti[yer + len(agir):]
            kucuk = kucult(cikti)
            yer = kucuk.find(agir, yer + len(sade))

    if metin[:1].isupper():
        cikti = _bas_harfi_buyut(cikti)
    return cikti


def agirlik(metin: str) -> int:
    """Cümlenin ne kadar ağır olduğunu ölçer. Küçük olan daha sade.

    Üç şeye bakıyor: ağır kelime sayısı, cümle uzunluğu ve virgülle
    uzayan kurulumlar. Üçü de aynı şeyin işareti — bir defada
    anlaşılmayan cümle.
    """
    kucuk = kucult(metin)
    puan = sum(6 for sozcuk in AGIR_SOZCUKLER if sozcuk in kucuk)
    puan += max(0, len(metin) - 110) // 20
    puan += max(0, metin.count(",") - 1) * 2
    return puan

# Bir cümle bundan uzunsa altyazıda üç öbeğe bölünüyor ve nefes alamıyor.
EN_UZUN_CUMLE = 165


# Siteye göndermeyen çağrıların izleri. Videonun sonunda tek bir eylem
# isteniyor (§ cagri.py) ve o eylem her zaman "siteye git" değil: yorum
# isteyen bir videoda marka adını aramak, olmayan bir sorunu bildirmek olurdu.
ETKILESIM_IZLERI = ("yoruma yaz", "yorumlara", "yoruma yazın", "kaydet", "gönder")


def senaryo_kontrol(sahne_metinleri: list[str], cagri_turu: str = "site") -> list[str]:
    """Üretilen senaryoyu yayına vermeden önce denetler.

    Dönen liste boşsa senaryo temiz. Boş değilse sorunlar sırayla yazılı;
    çağıran taraf ya düzeltiyor ya da o formatı atlayıp bir sonrakine
    geçiyor. Sessizce kötü bir video üretmek, hiç üretmemekten kötü.

    `cagri_turu` videonun sonunda hangi eylemin istendiğini söylüyor: siteye
    gönderen bir video markayı anmak zorunda, yorum isteyen bir video değil.
    """
    sorunlar: list[str] = []
    if len(sahne_metinleri) < 4:
        sorunlar.append(f"Sahne sayısı yetersiz: {len(sahne_metinleri)}")

    suzgec = TekrarSuzgeci()
    for i, metin in enumerate(sahne_metinleri):
        temiz = metin.strip()
        if not temiz:
            sorunlar.append(f"{i}. sahne boş")
            continue
        if len(temiz) > EN_UZUN_CUMLE:
            sorunlar.append(f"{i}. sahne çok uzun ({len(temiz)} harf)")
        if temiz[-1] not in ".!?…":
            sorunlar.append(f"{i}. sahne noktalamayla bitmiyor")
        kucuk = kucult(temiz)
        for tuzak in TIK_TUZAKLARI:
            if tuzak in kucuk:
                sorunlar.append(f"{i}. sahnede tık tuzağı: '{tuzak}'")
        # Son sahne çağrı: konunun kelimelerini yeniden kullanması doğru
        # olan. "Yükselenini hesapla" cümlesinin yükselenden söz etmemesi
        # gerekseydi ortada çağrı kalmazdı. Bu yüzden kapanışta yalnızca
        # birebir kopya tekrar sayılıyor, dağılmış örtüşme değil.
        kapanis_mi = i == len(sahne_metinleri) - 1
        for cumle in cumlelere_bol(temiz):
            if kapanis_mi:
                kokler = imza(cumle)
                birebir = bool(kokler) and " ".join(sorted(kokler)) in suzgec._birebir
                if birebir:
                    sorunlar.append(f"{i}. sahnede tekrar: '{cumle[:48]}…'")
            elif suzgec.tekrar_mi(cumle):
                sorunlar.append(f"{i}. sahnede tekrar: '{cumle[:48]}…'")
            suzgec._ekle(cumle)

    kapanis = kucult(" ".join(sahne_metinleri[-2:]))
    if cagri_turu == "site":
        if "astrova" not in kapanis and "astro-va" not in kapanis:
            sorunlar.append("Kapanışta çağrı yok (Astrova geçmiyor)")
    elif not any(iz in kapanis for iz in ETKILESIM_IZLERI):
        sorunlar.append("Kapanışta çağrı yok (istenen eylem geçmiyor)")

    return sorunlar
