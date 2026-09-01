"""Kanca motoru: videonun ilk üç saniyesi ve verdiği söz.

Reels'te tek bir karar var ve ilk saniyede veriliyor: kalmak ya da kaydırmak.
Önceki hâlde her formatın üç kancası vardı ve tarihe göre sırayla dönüyordu;
günde üç video üreten bir sistemde bu, aynı cümlenin üç günde bir geri gelmesi
demek. Hesabı takip eden biri için üçüncü tekrarda kanca kanca olmaktan
çıkıyor, jenerik oluyor.

İki şey değişti:

  · **Kategori** — kanca artık rastgele bir cümle değil, bir tür. Merak,
    çelişki, şaşırtan bilgi, soru, karşılaştırma, tanıdık sorun, kaçırma,
    test, gerilim, kişisel ilgi. Kategori performansla karşılaştırılabiliyor:
    "çelişki kancaları son yirmi videoda daha uzun izlettirdi" cümlesi ancak
    kancanın bir türü varsa kurulabiliyor.
  · **Söz** — her kancanın yanında, videonun o kancaya karşılık **vermek
    zorunda olduğu** cümle duruyor. Kanca ile söz aynı yerde yazılı olduğu
    için birbirinden ayrılamıyorlar. Karşılığı olmayan kanca tık tuzağıdır ve
    tık tuzağı bir kez çalışır, ikincisinde hesap güvenilmez olur.

Tekrar yasağı hafızadan geliyor: son üç haftada kullanılmış bir kanca
kimliği yeniden seçilmiyor. Hepsi kullanılmışsa en eskisi geri geliyor —
kancasız video üretmek, tekrar eden kancadan kötü.
"""
from __future__ import annotations

from dataclasses import dataclass

from .metin import kucult

# ── Kategoriler ─────────────────────────────────────────────

MERAK = "merak"                 # curiosity
CELISKI = "celiski"             # contradiction
SASIRTAN = "sasirtan"           # surprising fact
SORU = "soru"                   # question
KARSILASTIRMA = "karsilastirma" # comparison
SORUN = "sorun"                 # relatable problem
KACIRMA = "kacirma"             # "you may be missing this"
TEST = "test"                   # test / challenge
GERILIM = "gerilim"             # relationship tension
KISISEL = "kisisel"             # personal relevance

KATEGORILER = (
    MERAK, CELISKI, SASIRTAN, SORU, KARSILASTIRMA,
    SORUN, KACIRMA, TEST, GERILIM, KISISEL,
)


# Kaçınılan kalıplar. İlk üçü Türkçe içerik üretiminin en yorulmuş girişleri:
# hiçbiri bir şey söylemiyor, üçü de "bu bir içerik videosu" diye başlıyor ve
# izleyici cümlenin bittiği yeri beklemeden kaydırıyor.
KLISELER = (
    "bugün size",
    "bugün sizlere",
    "biliyor muydunuz",
    "astrolojiye göre",
    "hepimizin bildiği gibi",
    "gelin birlikte",
    "hazır mısınız",
    "bu videoda",
)


def klise_mi(metin: str) -> str:
    """Kanca yorulmuş bir kalıpla mı başlıyor. Bulunanı döner, yoksa boş dize."""
    kucuk = kucult(metin)
    for kalip in KLISELER:
        if kalip in kucuk:
            return kalip
    return ""


@dataclass(frozen=True)
class Kanca:
    """Bir kanca adayı: kimliği, türü, cümlesi ve verdiği söz.

    `kalip` ve `soz` biçimlendirme dizeleri; alanları bağlam sözlüğünden
    doluyor. `gereken` doldurulması zorunlu alanlar — biri eksikse aday hiç
    değerlendirilmiyor, çünkü yarım doldurulmuş bir kanca ("{ad} burcuysan")
    ekranda süslü parantezle çıkar.
    """

    kimlik: str
    kategori: str
    kalip: str
    soz: str
    gereken: tuple[str, ...] = ()

    def kurulabilir_mi(self, baglam: dict) -> bool:
        return all(str(baglam.get(alan, "")).strip() for alan in self.gereken)

    def kur(self, baglam: dict) -> tuple[str, str]:
        return self.kalip.format(**baglam), self.soz.format(**baglam)


# ── Kanca bankası ───────────────────────────────────────────
#
# Format başına en az beş, çoğunda yedi kanca ve hepsi ayrı kategoriden.
# Kimlikler sabit: performans kaydı kimliğe göre tutuluyor, cümle bir gün
# düzeltilse bile hangi kancanın ne getirdiği kaybolmasın.

_IKILI = ("a", "b")
_TEK = ("ad",)

BANKA: dict[str, tuple[Kanca, ...]] = {
    "burc_uyumu": (
        Kanca("uyum-celiski", CELISKI,
              "{a} ve {b} çiftine herkes 'olmaz' diyor; tablo başka bir şey söylüyor.",
              "Tablonun verdiği puanı birazdan göreceksin.", _IKILI),
        Kanca("uyum-soru", SORU,
              "{a} ile {b} gerçekten yürür mü?",
              "Cevabı yüz üzerinden bir sayı ve o sayının neyi ölçmediği.", _IKILI),
        Kanca("uyum-sasirtan", SASIRTAN,
              "{a} ve {b} uyumu yüz üzerinden {puan}.",
              "Bu sayının nereden geldiğini ve neyi hesaba katmadığını anlatacağım.",
              ("a", "b", "puan")),
        Kanca("uyum-gerilim", GERILIM,
              "{a} ve {b} aynı evde yaşıyorsa kavga hep aynı yerden çıkıyor.",
              "Sebebi karakter değil, hız farkı — birazdan göreceksin.", _IKILI),
        Kanca("uyum-kacirma", KACIRMA,
              "{a} ve {b} hakkında bakılan tek şey güneş burcu; asıl fark başka yerde.",
              "O yerin ne olduğunu videonun sonunda söylüyorum.", _IKILI),
        Kanca("uyum-karsilastirma", KARSILASTIRMA,
              "{a} beklemeyi bilir, {b} beklemeyi sevmez.",
              "İkisinin aynı ilişkide ne yaptığını anlatacağım.", _IKILI),
        Kanca("uyum-kisisel", KISISEL,
              "Biriniz {a} biriniz {b} ise bu video tam size.",
              "Puanınızı ve o puanın eksik bıraktığı şeyi göreceksiniz.", _IKILI),
    ),
    "gunun_burclari": (
        Kanca("gun-sorun", SORUN,
              "Bugün üç burç için gün, planladıkları gibi gitmiyor.",
              "Üçünü de tek tek söylüyorum.", ()),
        Kanca("gun-soru", SORU,
              "Bugün en zorlanacak üç burçtan biri seninki mi?",
              "Üçünü sayacağım, seninki varsa yorumlara yaz.", ()),
        Kanca("gun-kacirma", KACIRMA,
              "Bugünün asıl haberi üç burçta ve çoğu kişi kendi burcuna bile bakmadı.",
              "Üçü de burada.", ()),
        Kanca("gun-kisisel", KISISEL,
              "Bugün küçük bir karar, üç burç için günün tamamını çeviriyor.",
              "Hangi üç burç olduğunu ve kararın ne olduğunu söylüyorum.", ()),
        Kanca("gun-sasirtan", SASIRTAN,
              "Bugün üç burcun modu aynı: {mod}.",
              "Üçünü ve sebebini anlatacağım.", ("mod",)),
        Kanca("gun-test", TEST,
              "Üç burç sayacağım; seninki çıkarsa videoyu kaydet.",
              "Üçü de bugünün yorumundan geliyor.", ()),
    ),
    "tek_burc": (
        Kanca("tek-kisisel", KISISEL,
              "{ad} burcuysan bugün fark ettiğin o his tesadüf değil.",
              "Sebebini bugünün yorumundan okuyacağım.", _TEK),
        Kanca("tek-celiski", CELISKI,
              "{ad} burçları bugün yavaşlamalı deniyor; bugünün yorumu tersini söylüyor.",
              "Yorumun tamamını okuyacağım.", _TEK),
        Kanca("tek-soru", SORU,
              "{ad} burcunun bugün en çok zorlanacağı şey ne?",
              "Cevabı tek cümle ve bugünün yorumunda yazıyor.", _TEK),
        Kanca("tek-kacirma", KACIRMA,
              "{ad} burcuysan bugünün yorumunda gözden kaçan bir satır var.",
              "O satırı okuyacağım.", _TEK),
        Kanca("tek-sorun", SORUN,
              "{ad} burcuysan bugün bir karar seni yorduysa sebebi bu.",
              "Bugünün önerisini olduğu gibi söylüyorum.", _TEK),
        Kanca("tek-sasirtan", SASIRTAN,
              "{ad} burcunun bugünkü modu {mod} ve bunun bir sebebi var.",
              "Sebebini bugünün yorumu söylüyor.", ("ad", "mod")),
    ),
    "yukselen": (
        Kanca("yuk-sorun", SORUN,
              "Güneş burcun sana hiç uymuyorsa sorun sende değil.",
              "Neden uymadığını iki cümlede anlatacağım.", ()),
        Kanca("yuk-celiski", CELISKI,
              "Burcunu söylediğinde insanlar şaşırıyorsa yanlış burcu söylüyorsun.",
              "Doğrusunun nasıl bulunduğunu göstereceğim.", ()),
        Kanca("yuk-sasirtan", SASIRTAN,
              "Doğum saatindeki dört dakikalık hata, insanların seni gördüğü yüzü değiştiriyor.",
              "Nasıl olduğunu anlatacağım.", ()),
        Kanca("yuk-karsilastirma", KARSILASTIRMA,
              "Aynı gün doğan iki kişi dışarıdan bambaşka görünebiliyor.",
              "Farkın nereden çıktığını söyleyeceğim.", ()),
        Kanca("yuk-soru", SORU,
              "İnsanların sende ilk gördüğü şey hangi burcun?",
              "Güneş burcun değil — hangisi olduğunu anlatacağım.", ()),
        Kanca("yuk-kacirma", KACIRMA,
              "Çoğu kişi kendini yanlış burçta arıyor.",
              "Doğru yerin neresi olduğunu göstereceğim.", ()),
    ),
    "dogum_haritasi": (
        Kanca("nat-sasirtan", SASIRTAN,
              "Güneş burcun, doğum haritanın onda biri.",
              "Kalan dokuzun ne olduğunu sayacağım.", ()),
        Kanca("nat-celiski", CELISKI,
              "Astrolojide en çok bilinen şey, en az bilgi veren şey.",
              "Asıl bilgiyi veren üç yerleşimi anlatacağım.", ()),
        Kanca("nat-sorun", SORUN,
              "Burç yorumları sana hiç dokunmuyorsa sebebi basit.",
              "Sebebini ve yerine ne bakılacağını söyleyeceğim.", ()),
        Kanca("nat-karsilastirma", KARSILASTIRMA,
              "Burç yorumu on iki gruba aynı şeyi söyler; doğum haritası tek kişiye.",
              "Farkın nerede olduğunu göstereceğim.", ()),
        Kanca("nat-kacirma", KACIRMA,
              "Burcunu biliyorsun ama haritanın dokuz parçasını kimse söylemedi.",
              "Dokuzunu da sayacağım.", ()),
        Kanca("nat-soru", SORU,
              "Ay burcun neye ihtiyaç duyduğunu söyler; seninki ne?",
              "Nerede yazdığını göstereceğim.", ()),
    ),
    "mit_vs_gercek": (
        Kanca("mit-celiski", CELISKI,
              "Astroloji hakkında en çok tekrar edilen cümle yanlış.",
              "Doğrusunu tek cümlede söyleyeceğim.", ()),
        Kanca("mit-test", TEST,
              "Üç yaygın inanış sayacağım; üçünden kaçına inanıyorsun?",
              "Üçünün de doğrusunu söyleyeceğim.", ()),
        Kanca("mit-sasirtan", SASIRTAN,
              "Yükselen burcun doğum tarihinden çıkmıyor.",
              "Nereden çıktığını anlatacağım.", ()),
        Kanca("mit-sorun", SORUN,
              "Burcuna inanmıyorsan muhtemelen yanlış şeye inanmıyorsun.",
              "Neyin gerçekten ölçüldüğünü anlatacağım.", ()),
        Kanca("mit-soru", SORU,
              "Uyum tablosundaki puan neyi ölçüyor?",
              "Neyi ölçmediğini de söyleyeceğim.", ()),
    ),
    "mini_test": (
        Kanca("test-test", TEST,
              "Üç madde sayacağım; üçü de sendeyse {ad} burcusun demektir.",
              "Üçünü de {ad} burcunun tanımından okuyorum.", _TEK),
        Kanca("test-soru", SORU,
              "{ad} burcunun üç temel özelliğinden kaçı sende var?",
              "Üçünü sayıyorum, sen say.", _TEK),
        Kanca("test-kisisel", KISISEL,
              "{ad} burcu değilsen bile bu üç madde sana tanıdık gelebilir.",
              "Neden tanıdık geldiğini sonunda söyleyeceğim.", _TEK),
        Kanca("test-celiski", CELISKI,
              "{ad} burcunun tanımı sana uymuyorsa burcun yanlış değil.",
              "Neyin farklı olduğunu göstereceğim.", _TEK),
        Kanca("test-kacirma", KACIRMA,
              "{ad} burcunu tanımlayan üç madde var ve çoğu kişi ikisini biliyor.",
              "Üçünü de sayacağım.", _TEK),
    ),
    "element_karsilastirma": (
        Kanca("elem-karsilastirma", KARSILASTIRMA,
              "{element} burçları hızlanmak ister, {element_b} burçları sağlamlaştırmak.",
              "İkisinin aynı odada ne yaptığını anlatacağım.", ("element", "element_b")),
        Kanca("elem-gerilim", GERILIM,
              "{a} ile {b} arasındaki gerginlik karakterden değil, elementten çıkıyor.",
              "Nasıl çıktığını göstereceğim.", _IKILI),
        Kanca("elem-sasirtan", SASIRTAN,
              "On iki burç aslında dört gruba ayrılıyor: ateş, toprak, hava, su.",
              "Farkın ilişkide nereye denk düştüğünü iki burç üzerinden göstereceğim.",
              ()),
        Kanca("elem-soru", SORU,
              "{a} ve {b} aynı şeyi istiyor da farklı mı söylüyor?",
              "İkisinin tanımını yan yana koyacağım.", _IKILI),
        Kanca("elem-kisisel", KISISEL,
              "Burcun {a} ama kendini {b} gibi görüyorsan, bakman gereken şey element.",
              "İkisinin ne istediğini yan yana koyacağım.", _IKILI),
    ),
    "iliski_dinamigi": (
        Kanca("dinamik-gerilim", GERILIM,
              "{a} ve {b} ilişkisinde aynı tartışma dönüp duruyorsa sebebi tek.",
              "O sebebi ilişki analizinden okuyacağım.", _IKILI),
        Kanca("dinamik-soru", SORU,
              "{a} ile {b} arasında aşk mı zor, iletişim mi?",
              "İkisini de tek tek anlatacağım.", _IKILI),
        Kanca("dinamik-kacirma", KACIRMA,
              "Uyum puanına bakıp asıl bölümü kimse okumuyor.",
              "O bölümü okuyacağım.", ()),
        Kanca("dinamik-sorun", SORUN,
              "İlişkide 'anlaşamıyoruz' dediğin şey çoğu zaman ayrı hızda olmak.",
              "{a} ve {b} örneğinde nasıl göründüğünü anlatacağım.", _IKILI),
        Kanca("dinamik-karsilastirma", KARSILASTIRMA,
              "{a} güven ister, {b} heyecan ister.",
              "İkisinin aynı ilişkide nasıl buluştuğunu göstereceğim.", _IKILI),
    ),
}


# ── Seçim ───────────────────────────────────────────────────


def adaylar(format_: str, baglam: dict) -> list[Kanca]:
    """Bu format ve bu veri ile gerçekten kurulabilen kancalar."""
    return [k for k in BANKA.get(format_, ()) if k.kurulabilir_mi(baglam)]


def kanca_sec(
    format_: str,
    baglam: dict,
    tohum: int,
    kullanilmis: dict[str, str] | None = None,
    tercih_kategori: str = "",
) -> tuple[Kanca, str, str]:
    """Kancayı seçer ve cümlesini kurar.

    `kullanilmis`: kanca kimliği → en son kullanıldığı tarih. Son üç haftada
    kullanılmış bir kanca seçilmiyor; hepsi kullanılmışsa en eskisine
    dönülüyor. Kancasız bir video, tekrar eden bir kancadan kötü.

    `tercih_kategori`: deney motorunun önerdiği kategori. Öneri, o kategoriden
    kullanılabilir bir kanca varsa geçerli; yoksa sessizce görmezden geliniyor
    — performans önerisi yüzünden yanlış formatta bir kanca kurmak, o önerinin
    ölçtüğü şeyi de bozar.
    """
    kullanilmis = kullanilmis or {}
    havuz = adaylar(format_, baglam)
    if not havuz:
        raise ValueError(f"'{format_}' için kurulabilir kanca yok")

    if tercih_kategori:
        secilenler = [k for k in havuz if k.kategori == tercih_kategori]
        if secilenler:
            havuz = secilenler

    taze = [k for k in havuz if k.kimlik not in kullanilmis]
    if taze:
        secim = taze[tohum % len(taze)]
    else:
        # Hepsi kullanılmış: en eski tarihli geri geliyor. Aynı tarihe sahip
        # iki kanca varsa tohum karar veriyor, yani seçim yine deterministik.
        secim = sorted(havuz, key=lambda k: (kullanilmis.get(k.kimlik, ""), k.kimlik))[0]

    cumle, soz = secim.kur(baglam)
    return secim, cumle, soz
