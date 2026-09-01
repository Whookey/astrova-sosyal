"""Çağrı motoru: videonun sonunda istenen tek şey.

Önceki hâlde her videonun sonunda iki istek vardı: "Astrova'da hesapla" ve
"burcunu yoruma yaz". İkisi aynı cümlede duruyor ve birbirini yiyordu —
izleyici iki şey duyunca ikisini de yapmıyor. Üstelik istek çoğu zaman
videonun konusundan bağımsızdı: yükseleni anlatan bir video "doğum haritanı
çıkar" diyordu ve merak edilen şeyle yapılması istenen şey birbirini tutmuyordu.

Burada iki kural var:

  1. **Tek eylem.** Bir videonun sonunda bir tane istek duyuluyor. Yorum
     isteği açıklamada duruyor, çağrı videoda; ikisi aynı anda konuşmuyor.
  2. **Konunun devamı.** İstek, videonun anlattığı şeyin doğal devamı.
     Yükselen anlatıldıysa istek yükselen hesaplamak; uyum anlatıldıysa
     ikilinin uyumuna bakmak. "astro-va.com'a git" hiçbir şeyin devamı değil.

Hangi eylemin isteneceği videonun **amacına** bakıyor (`kimlik.py`): erişim
için kurulmuş bir video insanları siteye zorlamıyor, dönüşüm için kurulmuş bir
video da yorum istemiyor. Günün üç videosu üç ayrı amaçla üretildiği için üç
ayrı istek çıkıyor ve hesap tek bir cümleyi tekrarlayan bir panoya dönmüyor.
"""
from __future__ import annotations

from dataclasses import dataclass

from .kimlik import DONUSUM, ERISIM, ETKILESIM, KAYDETME, PAYLASIM, TRAFIK, Hedef

# ── Çağrı türleri ───────────────────────────────────────────

SITE = "site"        # siteye bir eylem için gönderiyor
YORUM = "yorum"      # yoruma yazmasını istiyor
KAYDET = "kaydet"    # kaydetmesini istiyor
PAYLAS = "paylas"    # birine göndermesini istiyor


@dataclass(frozen=True)
class Cagri:
    kimlik: str
    tur: str
    kalip: str

    def kur(self, baglam: dict) -> str:
        return self.kalip.format(**baglam)


# Siteye gönderen çağrılar hedefe göre ayrı. `{eylem}` hedefin fiili
# ("yükselenini hesapla"), `{adres}` yazılabilir adres.
#
# Adres cümlenin sonunda: önce ne yapılacağı, sonra nerede. Tersi olduğunda
# cümle reklam gibi başlıyor ve reklam gibi başlayan cümle dinlenmiyor.
SITE_CAGRILARI: dict[str, tuple[Cagri, ...]] = {
    "yukselen": (
        Cagri("yuk-hesapla", SITE,
              "Doğum saatini gir, yükselenin otuz saniyede çıksın: {adres}."),
        Cagri("yuk-ucretsiz", SITE,
              "Yükselenini ücretsiz hesaplamak istersen {adres} adresinde duruyor."),
        Cagri("yuk-merak", SITE,
              "Kendi yükselenini merak ettiysen {adres} sana söylüyor."),
    ),
    "uyum": (
        Cagri("uyum-ikili", SITE,
              "Kendi ikilinizin sayfası {adres} adresinde duruyor."),
        Cagri("uyum-puan", SITE,
              "İkinizin puanını {adres} adresinden görebilirsiniz."),
    ),
    "iliski_raporu": (
        Cagri("iliski-rapor", SITE,
              "İki doğum tarihini gir, gerçek uyumunuzu {adres} çıkarsın."),
        Cagri("iliski-derin", SITE,
              "Güneş burcunun ötesine bakan analiz {adres} adresinde."),
    ),
    "natal": (
        Cagri("nat-ucretsiz", SITE,
              "Kendi haritanı ücretsiz çıkarmak için {adres}."),
        Cagri("nat-saat", SITE,
              "Doğum tarihin, saatin ve şehrin yetiyor: {adres}."),
        Cagri("nat-tamami", SITE,
              "Haritanın tamamını {adres} adresinde, üyelik olmadan görebilirsin."),
    ),
    "gunluk_burc": (
        Cagri("gun-tamami", SITE,
              "Bugünün tamamı {adres} adresinde yazıyor."),
        Cagri("gun-yarin", SITE,
              "Her sabah yenileniyor: {adres}."),
    ),
    "gunluk": (
        Cagri("onikisi", SITE,
              "Kendi burcununkini {adres} adresinden okuyabilirsin."),
        Cagri("onikisi-hepsi", SITE,
              "On iki burcun bugünü {adres} adresinde duruyor."),
    ),
    # ── Uygulama ────────────────────────────────────────────
    #
    # Uygulama çağrısında adres söylenmiyor, uygulamanın **adı** söyleniyor
    # (`Hedef.konusulan`): kimse bir uygulamayı alan adıyla aramıyor, mağazada
    # adıyla arıyor. Mağaza bağlantısının tamamı açıklamada duruyor.
    #
    # İstenen şey her iki çağrıda da uygulamanın gerçekten yaptığı bir şey.
    # "Uygulamayı indir" tek başına bir sebep değil; indirme sebebi cümlenin
    # kendisinde geçiyor — sabah gelen yorum ya da burcun odası.
    "uygulama_gunluk": (
        Cagri("uyg-sabah", SITE,
              "Bunu her sabah okumak istersen {adres} bildirim olarak gönderiyor."),
        Cagri("uyg-kendi", SITE,
              "Kendi burcununki her gün {adres} içinde hazır oluyor."),
    ),
    "uygulama_oda": (
        Cagri("uyg-oda", SITE,
              "Kendi burcunun odası {adres} içinde; orada konuşuluyor."),
        Cagri("uyg-katil", SITE,
              "Aynı burçtan insanlar {adres} içindeki odada toplanıyor."),
    ),
}

# Siteye göndermeyen çağrılar. Bunlar da tek eylem: yorum isteyen video
# kaydetmeyi istemiyor.
YORUM_CAGRILARI = (
    Cagri("yorum-burc", YORUM, "Sen hangi burçsun? Yoruma yaz, ona bakalım."),
    Cagri("yorum-ikili", YORUM, "Sizin ikiliniz hangisi? Yoruma yazın."),
    Cagri("yorum-kac", YORUM, "Kaç madde çıktı? Yoruma yaz."),
    Cagri("yorum-katil", YORUM, "Sende de böyle mi? Yoruma yaz."),
)

KAYDET_CAGRILARI = (
    Cagri("kaydet-lazim", KAYDET, "Kaydet; bir dahaki sefere aramak zorunda kalmazsın."),
    Cagri("kaydet-akil", KAYDET, "Aklında kalsın diye kaydetmen yeterli."),
)

PAYLAS_CAGRILARI = (
    Cagri("paylas-kisi", PAYLAS, "Bu videoyu aklına gelen kişiye gönder."),
    Cagri("paylas-ikili", PAYLAS, "Bu ikiliyi yaşayan birine gönder."),
)

# Amacın hangi çağrı türünü istediği. Sıra tercih sırası: ilki kurulamazsa
# ikincisine düşülüyor.
AMAC_TURU = {
    ERISIM: (SITE,),
    ETKILESIM: (YORUM, SITE),
    PAYLASIM: (PAYLAS, YORUM),
    KAYDETME: (KAYDET, SITE),
    TRAFIK: (SITE,),
    DONUSUM: (SITE,),
}

# Yorum çağrısının konuya uyması gerekiyor: tek burcu anlatan bir videonun
# sonunda "sizin ikiliniz hangisi" diye sormak, videoyu izlememiş gibi durur.
YORUM_UYGUNLUGU = {
    "yorum-ikili": ("burc_uyumu", "element_karsilastirma", "iliski_dinamigi"),
    "yorum-kac": ("mini_test", "mit_vs_gercek"),
}
PAYLAS_UYGUNLUGU = {
    "paylas-ikili": ("burc_uyumu", "element_karsilastirma", "iliski_dinamigi"),
}


def _uygun(cagrilar: tuple[Cagri, ...], format_: str, uygunluk: dict) -> list[Cagri]:
    return [
        c for c in cagrilar
        if c.kimlik not in uygunluk or format_ in uygunluk[c.kimlik]
    ]


def cagri_sec(
    amac: str,
    hedef: Hedef,
    format_: str,
    tohum: int,
    kullanilmis: dict[str, str] | None = None,
    tercih_tur: str = "",
) -> tuple[Cagri, str]:
    """Videonun tek çağrısını seçer ve cümlesini kurar.

    `kullanilmis`: çağrı kimliği → son kullanım tarihi. Kancada olduğu gibi,
    yakın zamanda kullanılmış olan atlanıyor; hepsi kullanılmışsa en eskisi
    geri geliyor.
    """
    kullanilmis = kullanilmis or {}
    turler = AMAC_TURU.get(amac, (SITE,))

    # Uygulamaya gönderen bir videonun sonunda uygulamadan bahsedilmek
    # zorunda. Bu kural olmadan etkileşim amacı `AMAC_TURU` gereği yorum
    # çağrısını seçiyordu: video uygulamaya "yönlendirilmiş" sayılıyor,
    # ölçümde hedefi uygulama yazıyor, ama izleyici uygulamayı hiç duymuyordu.
    # Kural hedefin yanında duruyor çünkü bozulduğunda kimse fark etmiyor —
    # eksik olan şey söylenmeyen bir cümle.
    if hedef.anahtar.startswith("uygulama"):
        turler = (SITE,)
    elif tercih_tur:
        turler = (tercih_tur,) + tuple(t for t in turler if t != tercih_tur)

    havuz: list[Cagri] = []
    for tur in turler:
        if tur == SITE:
            havuz = list(SITE_CAGRILARI.get(hedef.anahtar, SITE_CAGRILARI["gunluk"]))
        elif tur == YORUM:
            havuz = _uygun(YORUM_CAGRILARI, format_, YORUM_UYGUNLUGU)
        elif tur == KAYDET:
            havuz = list(KAYDET_CAGRILARI)
        elif tur == PAYLAS:
            havuz = _uygun(PAYLAS_CAGRILARI, format_, PAYLAS_UYGUNLUGU)
        if havuz:
            break

    if not havuz:
        havuz = list(SITE_CAGRILARI["gunluk"])

    taze = [c for c in havuz if c.kimlik not in kullanilmis]
    aday = taze or sorted(havuz, key=lambda c: (kullanilmis.get(c.kimlik, ""), c.kimlik))
    secim = aday[tohum % len(aday)] if taze else aday[0]

    # Ekranda ve seste yalnızca alan adı geçiyor; tam yol açıklamada.
    baglam = {"adres": hedef.kisa, "eylem": hedef.eylem}
    return secim, secim.kur(baglam)
