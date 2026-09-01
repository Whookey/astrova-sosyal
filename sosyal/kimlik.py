"""Kimlik ve hedef: bir Reel'in nereye gönderdiği ve nasıl izlendiği.

Üretilen video Instagram'da kalıyor; işi orada bitmiyor. "Bu video işe yaradı
mı" sorusunun cevabı ancak videonun kendi kimliği varsa ve gönderdiği adres o
kimliği taşıyorsa verilebiliyor. Önceki hâlde ikisi de yoktu: her video
açıklamanın sonunda "astro-va.com" diyordu, hepsi aynı yere gidiyordu ve gelen
trafiğin hangi videodan geldiği hiçbir yerde yazmıyordu. Formatın hedefi
(`Gonderi.hedef`) hesaplanıyordu ama yalnızca senaryo dosyasına yazılıyor,
kimseye söylenmiyordu.

Burada üç iş var:

  · **Kimlik** — `ig_20260901_s02` gibi, tek bir videoyu gösteren sabit bir
    anahtar. Klasör adından değil tarih ve slottan türüyor: aynı video yeniden
    üretilse de kimliği değişmiyor.
  · **Hedef** — videonun konusunun doğal devamı olan sayfa. Yükselen anlatan
    video yükselen hesaplamaya, uyum anlatan video o çiftin uyum sayfasına
    gidiyor. Herkesi ana sayfaya göndermek, videoyu izleyip merak eden kişiden
    aradığı şeyi bir kez daha aramasını istemek demek.
  · **UTM** — hedefe eklenen ölçüm parametreleri. Sitede GA4 kurulu ve `utm_*`
    parametrelerini kendiliğinden okuyor; yani ölçüm için siteye yeni bir
    sistem kurulmuyor, var olanın anladığı dilde konuşuluyor.

**Bilinmesi gereken sınır:** Instagram'da açıklamadaki bağlantı tıklanabilir
değil. Tıklanabilir tek yer profildeki bağlantı ve onu API ile değiştirmek
mümkün değil — Instagram Graph API profil düzenlemesi sunmuyor. Dolayısıyla:

  · videoda yalnızca alan adı konuşuluyor ve görünüyor (`Hedef.kisa`) — tam
    yol 80 puntoda ekrana sığmıyor ve kimse akışta gördüğü otuz karakterlik
    bir yolu ezberlemiyor,
  · açıklamada tam yol yazıyor (`Hedef.yazili`), UTM'siz: tıklanamayan bir
    satıra sorgu dizesi eklemek yalnızca satırı okunmaz yapardı,
  · UTM'li tam adres `metadata.json` ve `reels/kimlikler.jsonl` içinde
    duruyor; profildeki bağlantıya konduğunda ya da bir gönderi öne
    çıkarıldığında ölçüm oradan yürüyor.

Yazılan adres de ölçülebilir kalıyor: her formatın hedefi ayrı bir yol ve
GA4'ün "açılış sayfası" raporu hangi formatın trafik getirdiğini yolun
kendisinden söylüyor. Bu, tıklanabilir bağlantı olmadan kurulabilen en güçlü
zincir — daha fazlasını iddia eden bir kurgu, ölçtüğünü sandığı şeyi ölçmüyor.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit, urlunsplit

# ── Kampanya sabitleri ──────────────────────────────────────

KAYNAK = "instagram"
ORTAM = "reels"
KAMPANYA = "astrova_reels"

# Videonun amacı. Üçü aynı gün aynı olmasın diye planlayıcı buna bakıyor
# (`plan.py`) ve performans karşılaştırması da amaç bazında yapılıyor: yüksek
# izlenme veren bir video ile siteye insan gönderen bir video aynı ölçekte
# karşılaştırılamaz. İkisi de değerli, ama ayrı yarışlarda.
ERISIM = "reach"
ETKILESIM = "engagement"
PAYLASIM = "share"
KAYDETME = "save"
TRAFIK = "traffic"
DONUSUM = "conversion"

AMACLAR = (ERISIM, ETKILESIM, PAYLASIM, KAYDETME, TRAFIK, DONUSUM)

# Amaçların üç öbeği. Günün üç videosu mümkün olduğunca üç ayrı öbekten
# geliyor: hepsi erişim olursa hesap büyür ama kimse siteye gelmez; hepsi
# dönüşüm olursa hesap reklam panosuna döner ve erişim düşer.
OBEKLER = {
    "kesif": (ERISIM, PAYLASIM),
    "topluluk": (ETKILESIM, KAYDETME),
    "urun": (TRAFIK, DONUSUM),
}


def uygulamaya_mi(amac: str, gun_sayisi: int = 0) -> bool:
    """Bu video uygulamaya mı, siteye mi göndersin.

    Karar amaca bakıyor, rastgele değil — çünkü ikisi farklı şeyler yapıyor:

      · **ürün** öbeği (trafik, dönüşüm) her zaman **siteye**. Hesaplayıcılar
        ve ücretli raporlar yalnızca sitede var; gelirin tamamı oradan geliyor.
        Bu videoları uygulamaya göndermek, satın alma yolunu bir mağaza
        indirmesinin arkasına saklamak olurdu.
      · **topluluk** öbeği (etkileşim, kaydetme) her zaman **uygulamaya**.
        Burç odaları, gönderiler ve günlük bildirim orada; sitede karşılığı
        yok.
      · **keşif** öbeği (erişim, paylaşım) kendi doğal çağrısında kalıyor —
        paylaş, kaydet ya da siteye bak. Onu da uygulamaya çevirmek, günün
        üç videosundan ikisini indirme isteğine dönüştürürdü ve hesap bir
        reklam panosuna benzemeye başlardı.

    Sonuç her gün aynı: **bir video uygulamaya, bir video siteye**, üçüncüsü
    erişim/paylaşım işini yapıyor.

    Planlayıcı günün üç videosunu üç ayrı öbekten seçtiği için sonuç doğal
    olarak "biri uygulamaya, biri siteye, biri dönüşümlü" oluyor — ayrıca bir
    sayaç tutmaya gerek kalmıyor.

    Kararın formata değil amaca bakmasının sebebi: para getiren üç format
    (`dogum_haritasi`, `yukselen`, `iliski_dinamigi`) zaten yalnızca ürün
    amaçları taşıyor (`FORMAT_AMACLARI`), yani bu kural onları kendiliğinden
    sitede tutuyor. Ayrıca bir format listesi tutmak, aynı kuralı iki yerde
    yazmak olurdu — ve o liste bir gün amaç tablosuyla ayrı düştüğünde günün
    topluluk videosu sessizce siteye düşüyordu: uygulamaya hiç video
    gitmeyen günler tam olarak böyle oluşuyordu.

    `gun_sayisi` artık karara girmiyor (karar tümüyle amaçtan çıkıyor) ama
    imzada duruyor: çağıranlar onu geçiyor ve kaldırmak, üç dosyada aynı anda
    değişiklik gerektirirdi.
    """
    if amac in OBEKLER["urun"]:
        return False
    return amac in OBEKLER["topluluk"]


@dataclass(frozen=True)
class Hedef:
    """Videonun gönderdiği yer.

    `adres` tam URL, `yazili` videoda ve açıklamada geçen yazılabilir hâli,
    `anahtar` ölçümde kullanılan kısa ad, `eylem` çağrının fiili.
    """

    anahtar: str
    adres: str
    eylem: str
    tanim: str = ""
    # Videoda **söylenen** ad. Boşsa alan adı konuşuluyor (site hedefleri).
    # Uygulama için gerekli: mağaza adresi `play.google.com` diye başlıyor ve
    # kimse bir uygulamayı alan adıyla aramıyor — "Astrova uygulaması" deniyor.
    konusulan: str = ""

    @property
    def yol(self) -> str:
        return urlsplit(self.adres).path or "/"

    @property
    def yazili(self) -> str:
        """Açıklamada yazılan adres: şemasız, UTM'siz, tam yol.

        Hedefin **kendi** sorgu dizesi korunuyor; düşen tek şey ölçüm
        parametreleri. Mağaza adresinde uygulamayı gösteren şey sorgunun
        kendisi (`?id=com.astrova.mobile`) ve onu atmak, açıklamaya çalışmayan
        bir adres yazmak olurdu.
        """
        parca = urlsplit(self.adres)
        sorgu = "&".join(
            p for p in parca.query.split("&") if p and not p.startswith("utm_")
        )
        adres = f"{parca.netloc}{parca.path}".replace("www.", "").rstrip("/")
        return f"{adres}?{sorgu}" if sorgu else adres

    @property
    def kisa(self) -> str:
        """Videoda **konuşulan** ve ekranda görünen adres: yalnızca alan adı.

        Tam yol ekrana sığmıyor. "astro-va.com/yukselen-burc-hesaplama" 80
        puntoda 800 pikselden geniş ve altyazı tek kelimeyi bölemiyor — kelime
        güvenli alanın dışına taşıyor. Taşmasa bile kimse akışta gördüğü
        otuz karakterlik bir yolu ezberlemiyor.

        Yol açıklamada duruyor ve ölçüm zaten `utm_content` ile yapılıyor;
        videonun işi doğru eylemi söylemek, adresi dikte etmek değil.
        """
        return self.konusulan or urlsplit(self.adres).netloc.replace("www.", "")


# Uygulamanın hangi içeriğin devamı olduğu.
#
# Uygulama bir "ikinci site" değil: hesaplayıcı ve ücretli rapor orada yok,
# olan şey günlük yorum bildirimi, burç odaları ve topluluk. Bu yüzden her
# video uygulamaya gönderilemiyor — doğum haritası anlatan bir videonun
# sonunda "uygulamayı indir" demek, izleyiciyi aradığı şeyin **olmadığı** yere
# göndermek olurdu ve indirilen uygulama ilk gün siliniyor.
#
# Aşağıdaki iki hedef, uygulamanın gerçekten yaptığı iki şey.
def _uygulama_hedefi(adres: str, format_: str) -> Hedef:
    """Formatın uygulamadaki doğal karşılığı."""
    if format_ in {"tek_burc", "gunun_burclari"}:
        return Hedef(
            "uygulama_gunluk",
            adres,
            "yorumunu her sabah al",
            "günlük burç yorumu bildirimi",
            konusulan="Astrova uygulaması",
        )
    return Hedef(
        "uygulama_oda",
        adres,
        "burç odana katıl",
        "burcunun topluluk odası",
        konusulan="Astrova uygulaması",
    )


def _birlestir(site: str, yol: str) -> str:
    return f"{site.rstrip('/')}/{yol.lstrip('/')}"


def hedef_sec(format_: str, veri: dict, baglam: dict | None = None) -> Hedef:
    """Formatın ve konunun doğal devamı olan sayfayı seçer.

    Sitede var olmayan hiçbir yol burada yazmıyor: adresler ya
    `/api/social/today` cevabındaki `links`/`url` alanlarından geliyor ya da
    sitede on iki burç için statik üretilen bir sayfaya karşılık düşüyor.
    """
    baglam = baglam or {}
    site = (veri.get("site") or "https://astro-va.com").rstrip("/")
    baglantilar = veri.get("links") or {}
    burc = baglam.get("burc", "")

    # Bu slot uygulamaya mı gidiyor.
    #
    # İki koşul da gerekiyor: mağaza adresi tanımlı olmalı (uygulama yayında
    # değilken indirilemeyecek bir şeyi anlatmak videoyu boşa harcar) ve
    # planlayıcı bu slotu uygulamaya ayırmış olmalı. İkisinden biri yoksa eski
    # davranış aynen sürüyor ve video siteye gidiyor.
    uygulama = (veri.get("uygulama") or "").strip()
    if uygulama and veri.get("uygulamaya"):
        return _uygulama_hedefi(uygulama, format_)

    if format_ in {"yukselen", "mini_test"}:
        return Hedef(
            "yukselen",
            baglantilar.get("rising") or _birlestir(site, "yukselen-burc-hesaplama"),
            "yükselenini hesapla",
            "ücretsiz yükselen burç hesaplama",
        )

    if format_ in {"burc_uyumu", "element_karsilastirma"}:
        # Çiftin kendi uyum sayfası: video hangi ikiliyi anlattıysa oraya.
        adres = (veri.get("pair") or {}).get("url") or baglantilar.get("synastry", "")
        return Hedef(
            "uyum",
            adres or _birlestir(site, "compatibility"),
            "ikinizin uyumuna bak",
            "iki burcun uyumu",
        )

    if format_ == "iliski_dinamigi":
        return Hedef(
            "iliski_raporu",
            baglantilar.get("synastry") or _birlestir(site, "iliski-raporu"),
            "ilişki raporunuzu çıkar",
            "iki doğum haritasına bakan ilişki raporu",
        )

    if format_ in {"dogum_haritasi", "mit_vs_gercek"}:
        return Hedef(
            "natal",
            baglantilar.get("natal") or _birlestir(site, "dogum-haritasi"),
            "doğum haritanı çıkar",
            "ücretsiz doğum haritası",
        )

    if format_ == "tek_burc" and burc:
        return Hedef(
            "gunluk_burc",
            baglam.get("burc_adresi") or _birlestir(site, f"horoscope/daily/{burc}"),
            "bugünün tamamını oku",
            "günlük burç yorumu",
        )

    return Hedef(
        "gunluk",
        baglantilar.get("daily") or _birlestir(site, "horoscope"),
        "kendi burcuna bak",
        "on iki burcun günlük yorumu",
    )


# ── Kimlik ──────────────────────────────────────────────────


def icerik_kimligi(tarih: str, slot: int) -> str:
    """`ig_20260901_s02` — bir videoyu gösteren sabit anahtar.

    Tarih ve slottan türüyor: aynı gün aynı slot yeniden üretilse de kimlik
    değişmiyor ve ölçüm tarafında iki ayrı satır oluşmuyor.
    """
    return f"ig_{tarih.replace('-', '')}_s{int(slot):02d}"


def deney_kimligi(boyutlar: dict[str, str]) -> str:
    """Bu videonun hangi varyant birleşimini denediği — okunabilir tek satır.

    Rastgele bir kimlik yerine varyantların kendisi yazılıyor: bir ay sonra
    "exp_7f2a kazandı" hiçbir şey anlatmıyor, "kanca=celiski · cagri=yukselen
    kazandı" anlatıyor. Kararın açıklanabilir olması, kararın kendisi kadar
    önemli — açıklanamayan bir kural bir süre sonra kimsenin dokunamadığı bir
    kurala dönüşüyor.
    """
    parcalar = [f"{ad}={deger}" for ad, deger in sorted(boyutlar.items()) if deger]
    return "·".join(parcalar) if parcalar else "varsayilan"


def utm_ekle(
    adres: str,
    *,
    icerik_id: str,
    format_: str,
    kampanya: str = KAMPANYA,
    ortam: str = ORTAM,
) -> str:
    """Hedef adrese ölçüm parametrelerini ekler.

    `utm_content` doğrudan içerik kimliği: ayrıca bir `content_id` parametresi
    taşınmıyor. GA4 `utm_content` alanını kendi boyutu olarak tutuyor ve iki
    ayrı parametre, iki ayrı yerde bakılan aynı veri demek olurdu.

    Var olan sorgu parametreleri korunuyor — hedef adresin kendi sorgusu
    olabilir ve onu düşürmek kişiyi yanlış sayfaya götürür.
    """
    parca = urlsplit(adres)
    olculer = urlencode(
        {
            "utm_source": KAYNAK,
            "utm_medium": ortam,
            "utm_campaign": kampanya,
            "utm_content": icerik_id,
            "utm_term": format_,
        }
    )
    sorgu = f"{parca.query}&{olculer}" if parca.query else olculer
    return urlunsplit((parca.scheme, parca.netloc, parca.path, sorgu, parca.fragment))


@dataclass
class Kimlik:
    """Bir videonun ölçüm kimliği. `metadata.json` içine olduğu gibi yazılıyor.

    Alan adları İngilizce çıkıyor (`sozluk`): bu satırlar bir insan için değil,
    GA4 ve tablo tarafındaki karşılıkları için yazılıyor ve orada `utm_content`,
    `campaign`, `intent` diye aranıyorlar.
    """

    icerik_id: str
    tarih: str
    slot: int
    format: str
    konu: str
    amac: str
    hedef: str
    hedef_adresi: str
    olculu_adres: str
    kanca_varyanti: str = ""
    kanca_kategorisi: str = ""
    cagri_varyanti: str = ""
    aciklama_varyanti: str = ""
    gorsel_varyanti: str = ""
    uzunluk_kademesi: str = ""
    deney_id: str = ""
    seri: str = ""
    kampanya: str = KAMPANYA
    platform: str = KAYNAK
    kaynak: str = "organic"
    ortam: str = ORTAM
    yayinlandi_mi: bool = False
    gonderi_id: str = ""
    sure_sn: float = 0.0

    def sozluk(self) -> dict:
        govde = {
            "content_id": self.icerik_id,
            "date": self.tarih,
            "slot": self.slot,
            "format": self.format,
            "topic": self.konu,
            "intent": self.amac,
            "destination": self.hedef,
            "destination_url": self.hedef_adresi,
            "tracked_url": self.olculu_adres,
            "hook_variant": self.kanca_varyanti,
            "hook_category": self.kanca_kategorisi,
            "cta_variant": self.cagri_varyanti,
            "caption_variant": self.aciklama_varyanti,
            "visual_variant": self.gorsel_varyanti,
            "length_bucket": self.uzunluk_kademesi,
            "experiment_id": self.deney_id,
            "series": self.seri,
            "campaign": self.kampanya,
            "platform": self.platform,
            "source": self.kaynak,
            "medium": self.ortam,
            "published": self.yayinlandi_mi,
            "duration_s": self.sure_sn,
        }
        if self.gonderi_id:
            govde["media_id"] = self.gonderi_id
        return govde


def kimlik_kur(
    *,
    tarih: str,
    slot: int,
    format_: str,
    konu: str,
    amac: str,
    hedef: Hedef,
    varyantlar: dict[str, str] | None = None,
    seri: str = "",
) -> Kimlik:
    """Videonun ölçüm kimliğini kurar."""
    varyantlar = {a: d for a, d in (varyantlar or {}).items() if d}
    icerik_id = icerik_kimligi(tarih, slot)
    return Kimlik(
        icerik_id=icerik_id,
        tarih=tarih,
        slot=slot,
        format=format_,
        konu=konu,
        amac=amac,
        hedef=hedef.anahtar,
        hedef_adresi=hedef.adres,
        olculu_adres=utm_ekle(hedef.adres, icerik_id=icerik_id, format_=format_),
        kanca_varyanti=varyantlar.get("kanca", ""),
        kanca_kategorisi=varyantlar.get("kanca_kategori", ""),
        cagri_varyanti=varyantlar.get("cagri", ""),
        aciklama_varyanti=varyantlar.get("aciklama", ""),
        gorsel_varyanti=varyantlar.get("gorsel", ""),
        uzunluk_kademesi=varyantlar.get("uzunluk", ""),
        deney_id=deney_kimligi(varyantlar),
        seri=seri,
    )


def uzunluk_kademesi(saniye: float) -> str:
    """Süreyi karşılaştırılabilir üç kademeye indirir.

    Saniyenin kendisiyle karşılaştırma yapılamıyor: 28.4 ile 28.9 saniyelik iki
    video ayrı varyant değil. Kademe, "kısa video mu daha iyi tutuyor"
    sorusunun cevaplanabilir hâli.
    """
    if saniye < 22:
        return "kisa"
    if saniye <= 32:
        return "orta"
    return "uzun"
