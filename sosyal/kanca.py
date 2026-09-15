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

    @property
    def somut(self) -> bool:
        """Kanca ilk cümlede ada gelen bir özne taşıyor mu.

        Doldurulacak alanı olan bir kanca ("{ad} burcunun üç temel
        özelliğinden…") ekranda bir burç adıyla çıkıyor; olmayan
        ("Astroloji hakkında en çok tekrar edilen cümle yanlış.") kimseye
        özel değil. `gereken` bunun ölçüsü: alan istiyorsa cümlede o alan
        geçiyor demek.
        """
        return bool(self.gereken)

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
        # Kanca puanı "yüz üzerinden" diye kurduğunda, aynı cümleyi kuran
        # BİLGİ sahnesi tekrar süzgecine takılıyor ve format üretim anında
        # düşüyordu. Sayı kancada kalıyor, cümlesi değişiyor.
        Kanca("uyum-sasirtan", SASIRTAN,
              "{a} ve {b} için çıkan {puan} sayısı, ikinizi hiç tanımadan verilmiş.",
              "Neye baktığını ve neyi atladığını söylüyorum.",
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
        # ── Rotasyon daraldıktan sonra eklenenler ─────────────────────
        # Bu format artık neredeyse her gün ürün slotunu taşıyor, yani
        # kancası en hızlı tükenen banka burası.
        Kanca("uyum-merak", MERAK,
              "{a} ve {b} için çıkan sayıyı görmeden önce bilmen gereken bir şey var.",
              "{puan} sayısının neye baktığını söylüyorum.", ("a", "b", "puan")),
        Kanca("uyum-sorun", SORUN,
              "{a} ve {b} ilişkisinde tartışma hep aynı cümleyle bitiyorsa, puan bunu göstermiyor.",
              "Puanın neyi ölçtüğünü ve neyi atladığını anlatacağım.", _IKILI),
        Kanca("uyum-test", TEST,
              "{a} ve {b} çiftine sen kaç puan verirdin?",
              "Tablonun verdiği sayı {puan} — neye baktığını anlatacağım.",
              ("a", "b", "puan")),
    ),
    "gunun_burclari": (
        # Adı geçen burç, anlatılan üç burcun ilki olmak zorunda; `icerik.py`
        # odak burcunu listenin başına alarak bunu garanti ediyor.
        Kanca("gun-kisisel-ad", KISISEL,
              "Bugün üç burcun günü diğerlerinden ayrılıyor ve ilki {ad}.",
              "Üçünü de tek tek okuyorum.", _TEK),
        Kanca("gun-soru-ad", SORU,
              "Bugün {ad} burcunda işler hangi yöne gidiyor?",
              "Onunla başlıyorum, arkasından iki burç daha geliyor.", _TEK),
        Kanca("gun-kacirma-ad", KACIRMA,
              "Bugün {ad} burcu için söyleneni çoğu kişi kaçırdı.",
              "Onu ve yanındaki iki burcu okuyorum.", _TEK),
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
        # ── Rotasyon daraldıktan sonra eklenenler ─────────────────────
        # Bankadaki dokuz kancanın beşi soyuttu; aşağıdakiler {ad} taşıyor,
        # yani taze somut havuzu büyüyor (§somutluk kuralı).
        Kanca("gun-merak-ad", MERAK,
              "{ad} burcunun bugünü {mod} ile başlıyor.",
              "Önce {ad} burcunu, sonra iki burcu daha okuyacağım.", ("ad", "mod")),
        Kanca("gun-sorun-ad", SORUN,
              "{ad} burcuysan bugün bir şey ters gittiyse sebebi bugünün temasında.",
              "Temayı söyleyeceğim, sonra iki burç daha.", _TEK),
        Kanca("gun-test-ad", TEST,
              "{ad} burcuysan bugünkü modun {mod} mu?",
              "Bugünün yorumunu okuyup karşılaştıracağım.", ("ad", "mod")),
        Kanca("gun-celiski-ad", CELISKI,
              "{ad} burcunun bugünü, dün söylenenin tam tersi.",
              "Üç burcun bugününü sırayla okuyacağım, ilki {ad}.", _TEK),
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
        # ── Rotasyon daraldıktan sonra eklenenler ─────────────────────
        # Altı format haftanın tamamını taşıyor; 21 günlük tekrar yasağı
        # altında altı kanca bir haftada tükeniyor ve seçim "eski somut"a
        # düşüyordu. Hepsi {ad} taşıyor (§somutluk kuralı).
        Kanca("tek-merak", MERAK,
              "{ad} burcunun bugünü tek kelimeyle özetleniyor: {mod}.",
              "O kelimenin bugün ne anlama geldiğini açacağım.", ("ad", "mod")),
        Kanca("tek-karsilastirma", KARSILASTIRMA,
              "{ad} burcunun bugünü dünden tek bir şeyle ayrılıyor.",
              "O şeyin ne olduğunu bugünün yorumundan okuyacağım.", _TEK),
        Kanca("tek-test", TEST,
              "{ad} burcuysan bugünün yorumundaki bir cümle sana fazla tanıdık gelecek.",
              "O cümleyi olduğu gibi okuyacağım.", _TEK),
        Kanca("tek-gerilim", GERILIM,
              "{ad} burcunun bugün en çok zorlanacağı konu belli.",
              "O konunun ne olduğunu bugünün yorumu söylüyor.", _TEK),
    ),
    "yukselen": (
        # Somut kancalar başta: §ölçüm, kancada burç adı geçmeyen yükselen
        # videosu 123 izlenmede kaldı ve ortalama 1.6 saniye izlendi — yani
        # izleyicilerin çoğu ilk cümle bitmeden kaydırdı. Adı geçen burç
        # videonun konusu değil, muhatabı: anlatılan şey (güneş burcu ile
        # yükselenin farkı) zaten herkes için aynı ve kanca da bunu vaat
        # ediyor, o yüzden söz tutuluyor.
        Kanca("yuk-kisisel-ad", KISISEL,
              "{ad} burcusun ama kimse sana {ad} demiyorsa sorun burcunda değil.",
              "Sebebi tek bir hesapta ve o hesabı gösteriyorum.", _TEK),
        Kanca("yuk-soru-ad", SORU,
              "Seni {ad} sanmayan insanlar aslında hangi burcunu görüyor?",
              "Cevabı bir hesap veriyor; nasıl çalıştığını gösteriyorum.", _TEK),
        Kanca("yuk-celiski-ad", CELISKI,
              "{ad} burcunun tanımı sana uymuyor olabilir; yine de {ad} burcusun.",
              "Uymayan kısmın nereden geldiğini söylüyorum.", _TEK),
        Kanca("yuk-sorun", SORUN,
              "Güneş burcun sana hiç uymuyorsa sorun sende değil.",
              "Neden uymadığını iki cümlede anlatacağım.", ()),
        Kanca("yuk-celiski", CELISKI,
              "Burcunu söylediğinde insanlar şaşırıyorsa yanlış burcu söylüyorsun.",
              "Doğrusunun nasıl bulunduğunu göstereceğim.", ()),
        Kanca("yuk-sasirtan", SASIRTAN,
              "Dünyada senin gibi milyonlarca {ad} burcu var; hiçbiri sana benzemiyor.",
              "Farkı yaratan şeyin adını söylüyorum.", _TEK),
        Kanca("yuk-karsilastirma", KARSILASTIRMA,
              "İki {ad} burcu yan yana durduğunda birbirine hiç benzemeyebilir.",
              "İkisini ayıran şeyi gösteriyorum.", _TEK),
        Kanca("yuk-soru", SORU,
              "İnsanların sende ilk gördüğü şey hangi burcun?",
              "Güneş burcun değil — hangisi olduğunu anlatacağım.", ()),
        Kanca("yuk-kacirma", KACIRMA,
              "Çoğu kişi kendini yanlış burçta arıyor.",
              "Doğru yerin neresi olduğunu göstereceğim.", ()),
    ),
    "dogum_haritasi": (
        Kanca("nat-kisisel-ad", KISISEL,
              "{ad} burcusun — bu, haritandaki on yerleşimden yalnızca biri.",
              "Kalan dokuzun ne söylediğini sayıyorum.", _TEK),
        Kanca("nat-soru-ad", SORU,
              "{ad} burcu olduğunu biliyorsun; peki Ay burcunu biliyor musun?",
              "Nerede yazdığını ve neyi anlattığını söylüyorum.", _TEK),
        Kanca("nat-kacirma-ad", KACIRMA,
              "{ad} burcu diye okuduğun her şey haritanın onda birinden çıkıyor.",
              "Kalan dokuzunu tek tek sayıyorum.", _TEK),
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
              "{ad} yorumu herkese aynı şeyi söylüyor; doğum haritası yalnız sana.",
              "Aradaki farkı tek tek gösteriyorum.", _TEK),
        Kanca("nat-kacirma", KACIRMA,
              "Burcunu biliyorsun ama haritanın dokuz parçasını kimse söylemedi.",
              "Dokuzunu da sayacağım.", ()),
        Kanca("nat-soru", SORU,
              "Ay burcun neye ihtiyaç duyduğunu söyler; seninki ne?",
              "Nerede yazdığını göstereceğim.", ()),
    ),
    "mit_vs_gercek": (
        Kanca("mit-kisisel-ad", KISISEL,
              "{ad} burcu hakkında okuduklarının çoğu sana değil, on iki gruptan birine yazılmış.",
              "En çok tekrar edilen iki inanışı alıp doğrusunu söylüyorum.", _TEK),
        Kanca("mit-soru-ad", SORU,
              "{ad} burcusun diye anlatılan şeylerden kaçı gerçekten doğru?",
              "İkisini alıyorum, doğrusunu yanına koyuyorum.", _TEK),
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
        # ── Rotasyon daraldıktan sonra eklenenler ─────────────────────
        Kanca("test-sorun", SORUN,
              "{ad} burcu olduğunu söylediğin anda insanlar hep aynı şeyi varsayıyor.",
              "Gerçekte hangi üç şeyin doğru olduğunu sayacağım.", _TEK),
        Kanca("test-sasirtan", SASIRTAN,
              "{ad} burcunu anlatan üç madde var ve üçüncüsü çoğu kişiyi şaşırtıyor.",
              "Üçünü de sırayla sayacağım.", _TEK),
        Kanca("test-karsilastirma", KARSILASTIRMA,
              "{ad} burcunun tanımı ile kendini görme biçimin aynı mı?",
              "Üç maddeyi sayacağım, sen karşılaştır.", _TEK),
        Kanca("test-merak", MERAK,
              "{ad} burcunu üç maddede anlatacağım.",
              "Kaçının sende tuttuğunu sayarak izleyebilirsin.", _TEK),
    ),
    "element_karsilastirma": (
        Kanca("elem-karsilastirma", KARSILASTIRMA,
              "{element} burçları hızlanmak ister, {element_b} burçları sağlamlaştırmak.",
              "İkisinin aynı odada ne yaptığını anlatacağım.", ("element", "element_b")),
        Kanca("elem-gerilim", GERILIM,
              "{a} ile {b} arasındaki gerginlik karakterden değil, elementten çıkıyor.",
              "Nasıl çıktığını göstereceğim.", _IKILI),
        # Somutluk: diğer dört kancanın hepsi {a}/{b} taşıyor, bu ikisi
        # taşımıyordu — bankadaki tek soyut kalıntıydı (§somutluk kuralı).
        Kanca("elem-sasirtan", SASIRTAN,
              "{a} ve {b} iki ayrı burç ama aslında sadece dört element var: "
              "ateş, toprak, hava, su.",
              "{a} ile {b}'nin hangi elementten olduğunu ve farkın nereden "
              "çıktığını göstereceğim.",
              _IKILI),
        Kanca("elem-soru", SORU,
              "{a} ve {b} aynı şeyi istiyor da farklı mı söylüyor?",
              "İkisinin tanımını yan yana koyacağım.", _IKILI),
        Kanca("elem-kisisel", KISISEL,
              "Burcun {a} ama kendini {b} gibi görüyorsan, bakman gereken şey element.",
              "İkisinin ne istediğini yan yana koyacağım.", _IKILI),
        # ── Rotasyon daraldıktan sonra eklenenler ─────────────────────
        Kanca("elem-sorun", SORUN,
              "{a} ve {b} aynı şeyi isteyip farklı hızda istediği için tartışıyor.",
              "İkisinin hızını yan yana koyacağım.", _IKILI),
        Kanca("elem-merak", MERAK,
              "{a} {element}, {b} {element_b} — fark tam olarak burada başlıyor.",
              "Farkın günlük hayatta nasıl göründüğünü göstereceğim.",
              ("a", "b", "element", "element_b")),
        Kanca("elem-celiski", CELISKI,
              "{a} ile {b} uyumsuz sayılıyor; oysa ikisi de aynı şeyin peşinde.",
              "Neyin peşinde olduklarını söyleyeceğim.", _IKILI),
        Kanca("elem-kacirma", KACIRMA,
              "{a} ve {b} arasındaki farkı burçta arayanlar elementi atlıyor.",
              "Elementin ne dediğini göstereceğim.", _IKILI),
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
              "{a} ve {b} örneğinde o bölümü okuyacağım.", _IKILI),
        Kanca("dinamik-sorun", SORUN,
              "İlişkide 'anlaşamıyoruz' dediğin şey çoğu zaman ayrı hızda olmak.",
              "{a} ve {b} örneğinde nasıl göründüğünü anlatacağım.", _IKILI),
        Kanca("dinamik-karsilastirma", KARSILASTIRMA,
              "{a} güven ister, {b} heyecan ister.",
              "İkisinin aynı ilişkide nasıl buluştuğunu göstereceğim.", _IKILI),
        # ── Rotasyon daraldıktan sonra eklenenler ─────────────────────
        Kanca("dinamik-merak", MERAK,
              "{a} ve {b} ilişkisinde kimsenin konuşmadığı bir dinamik var.",
              "Onu tek tek anlatacağım.", _IKILI),
        Kanca("dinamik-celiski", CELISKI,
              "{a} ve {b} için yüksek puan çıkıyor ama ilişki zorlanıyorsa sebebi puan değil.",
              "Asıl sebebi ilişki analizinden okuyacağım.", _IKILI),
        Kanca("dinamik-kisisel", KISISEL,
              "Biriniz {a} biriniz {b} ise şu cümle tanıdık gelecek.",
              "Cümlenin sebebini anlatacağım.", _IKILI),
        Kanca("dinamik-sasirtan", SASIRTAN,
              "{a} ve {b} arasındaki asıl fark güneş burcunda değil.",
              "Nerede olduğunu göstereceğim.", _IKILI),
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

    # Somutluk kategoriden önce geliyor. İlk sekiz videoda kancasında burç
    # adı geçen dördü 1035–5082 izlenme aldı, geçmeyen dördü 123–498: iki
    # küme hiç çakışmıyor ve ortalama izlenme süresi 8.9 saniyeye karşı 3.2.
    # Aynı veride kanca **kategorisi** hiçbir ayrım üretmedi.
    #
    # Ama somutluk tekrar yasağını ezmiyor. Sıra şu: taze somut, taze soyut,
    # eski somut, kalan. Yani bir kancayı üç hafta içinde ikinci kez
    # kullanmaktansa soyut ama duyulmamış olanı seçiyor — soyut kanca az
    # izlettiriyor, tekrar eden kanca ise hesabı şablona benzetiyor ve
    # ikincisi geri alınamıyor. Bankada format başına üç somut kanca var;
    # taze somut havuzu düzenli tükeniyorsa çözüm sıralamayı bozmak değil,
    # somut kanca eklemek.
    somutlar = [k for k in havuz if k.somut]
    tazeler = [k for k in havuz if k.kimlik not in kullanilmis]
    for oncelik in (
        [k for k in somutlar if k.kimlik not in kullanilmis],
        tazeler,
        somutlar,
    ):
        if oncelik:
            havuz = oncelik
            break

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
