"""Ağa çıkmadan çalışan denetimler.

    venv\\Scripts\\python testler.py

Dış bağımlılık yok, pytest gerekmiyor: sistemin tamamı üç dosyalık bir sanal
ortamda çalışıyor ve yalnızca test için dördüncü bir paket kurmak, kurulumu
zorlaştırmaktan başka işe yaramaz.

Buradaki testler videonun **kalitesini** değil, kaliteyi bozan bilinen
hataları koruyor: tekrar eden cümle, kelime kırıntısına dönen altyazı,
güvenli alanın dışına taşan yazı, bozuk burç sembolü. Hepsi bir kez gerçekten
oldu.
"""
from __future__ import annotations

import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

from sosyal import altyazi, burc_simge, metin  # noqa: E402
from sosyal.animasyon import ALTYAZI_TABAN, KENAR, YAZI_GENISLIGI  # noqa: E402
from sosyal.ayar import GENISLIK, YUKSEKLIK  # noqa: E402

gecen = 0
kalan: list[str] = []


def kontrol(ad: str, kosul: bool, ayrinti: str = "") -> None:
    global gecen
    if kosul:
        gecen += 1
    else:
        kalan.append(f"{ad}{' — ' + ayrinti if ayrinti else ''}")


def _zamanla(cumle: str, pay: float = 0.42):
    """Cümleyi eşit aralıklı sahte kelime zamanlamasına çevirir."""
    return [(k, i * pay, i * pay + pay * 0.86) for i, k in enumerate(cumle.split())]


# ── Tekrar süzgeci ──────────────────────────────────────────

s = metin.TekrarSuzgeci()
s.suz("Başak ve Aslan uyumlu mu? Herkesin verdiği cevap yanlış.")
s.suz("Tablolar 68 diyor. Ama o puan sadece iki güneş burcuna bakıyor.")
ozet = s.suz(
    "Başak ve Aslan arasındaki ilişki 68 puanlık bir uyum tablosu çiziyor. "
    "Ateş hızlanmak, toprak sağlamlaştırmak ister."
)
kontrol(
    "Puanı tekrar eden cümle düşüyor",
    "puanlık" not in ozet,
    ozet,
)
kontrol("Yeni bilgi kalıyor", "Ateş hızlanmak" in ozet, ozet)
kontrol(
    "Birebir tekrar tamamen düşüyor",
    s.suz("Ateş hızlanmak, toprak sağlamlaştırmak ister.") == "",
)

# ── Duraksama ───────────────────────────────────────────────

durak = metin.duraklama_ekle("Tablolar 68 diyor. Ama o puan yetmiyor.")
kontrol("Dönüş kelimesinden önce duraksama açılıyor", "diyor…" in durak, durak)
kontrol("Duraksama etiket üretmiyor", "<" not in durak and "/>" not in durak, durak)
kontrol(
    "Tek cümlede duraksama açılmıyor",
    "…" not in metin.duraklama_ekle("Tek bir cümle var."),
)

vurgu = metin.vurgu_noktalamasi("Bugün Akrep burcu öne çıkıyor", ["akrep"])
kontrol("Vurgudan önce virgül var", "Bugün, Akrep" in vurgu, vurgu)
kontrol("Vurgu etiket üretmiyor", "<" not in vurgu, vurgu)

# Bağlaçtan sonra vurgu virgülü konmuyor.
#
# Yayımlanmış bir videonun altyazısında görülen hâli: "Balık ve, Kova
# hakkında bakılan tek şey güneş burcu." Hata yazıda kalmıyor, aynı metin
# seslendiriliyor ve virgül orada duraksama olarak okunuyor. En çok izlenen
# üç format da cümlesinde iki burç adını "ve" ile bağlıyor.
for _cumle, _kelimeler, _olmamali in (
    ("Balık ve Kova hakkında bakılan tek şey güneş burcu.", ["Balık", "Kova"], "ve,"),
    ("Koç ve Aslan çiftine herkes olmaz diyor.", ["Koç", "Aslan"], "ve,"),
    ("Boğa ile Yay aynı şeyi ister.", ["Boğa", "Yay"], "ile,"),
    ("Terazi ya da Akrep olabilir.", ["Terazi", "Akrep"], "da,"),
):
    _sonuc = metin.vurgu_noktalamasi(_cumle, _kelimeler)
    kontrol(
        f"Bağlaçtan sonra virgül yok: {_olmamali}",
        _olmamali not in _sonuc,
        _sonuc,
    )

# Bağlaç kuralı gerçek vurguyu kapatmıyor: virgül alması gereken yerde alıyor.
_sayi = metin.vurgu_noktalamasi("İkizler burcunun bugünü 73 puanla başlıyor.", ["73"])
kontrol("Bağlaç olmayan yerde vurgu virgülü duruyor", "bugünü, 73" in _sayi, _sayi)

# Alan adı altyazıda ikiye bölünmüyor.
#
# Seslendirme "astro-va.com" kelimesini iki zamanlama parçası olarak
# döndürüyor ("astro-va." + "com"). Bölme puanı noktayı cümle sonu saydığı
# için öbek tam oradan kesiliyor ve çağrı sahnesi "…sayfası astro-va." /
# "com adresinde duruyor." diye çıkıyordu. Adres her videonun son satırı.
def _zamanlanmis(sozcukler: list[str], pay: float = 0.5):
    return [(w, i * pay, i * pay + pay * 0.84) for i, w in enumerate(sozcukler)]


_adres = altyazi.bolumle(
    _zamanlanmis(
        ["Kendi", "ikilinizin", "sayfası", "astro-va.", "com", "adresinde", "duruyor."]
    )
)
_adres_metni = " ".join(b.metin for b in _adres)
kontrol("Alan adı tek parça kalıyor", "astro-va.com" in _adres_metni, _adres_metni)
kontrol(
    "Alan adının ortasına boşluk girmiyor",
    "astro-va. com" not in _adres_metni,
    _adres_metni,
)

# Birleştirme gerçek cümle sonlarını bozmuyor.
# Cümleler öbek tavanını (46 harf) birlikte aşacak kadar uzun olmali, yoksa
# bölünmemesi doğru cevap olur ve test bir şey sınamaz.
_iki = altyazi.bolumle(
    _zamanlanmis(
        ["Birinci", "cümlemiz", "burada", "tamamen", "bitti.",
         "İkinci", "cümlemiz", "hemen", "ardından", "başladı."]
    )
)
kontrol("Gerçek cümle sonu hâlâ bölünüyor", len(_iki) >= 2, str(len(_iki)))
kontrol(
    "Bölme noktası cümle sonunda",
    any(b.metin.rstrip().endswith("bitti.") for b in _iki),
    " | ".join(b.metin for b in _iki),
)

# Etiket kırıntısı temizligi. Gercekte yasanan sey: ElevenLabs metni
# normallestirirken `<` isaretini dusuruyor ve geriye okunabilir bir kalinti
# kaliyor — ses onu okuyor, altyazi da gosteriyordu.
kirli = 'Bugün break time="0.18s" /> sakin bir gün <break time="0.30s" /> gerçekten'
kontrol(
    "Başı kesilmiş etiket de temizleniyor",
    metin.ssml_temizle(kirli) == "Bugün sakin bir gün gerçekten",
    metin.ssml_temizle(kirli),
)

from sosyal.seslendirme import _etiket_kirintisi  # noqa: E402

for parca in ("break", "/>", 'time="0.18s"', "0.18s"):
    kontrol(f"Altyazı süzgeci {parca!r} kırıntısını atıyor", _etiket_kirintisi(parca))
for saglam in ("Akrep", "18", "saniye", "gün"):
    kontrol(f"Altyazı süzgeci {saglam!r} kelimesini tutuyor", not _etiket_kirintisi(saglam))

# ── TTS normalizasyonu ──────────────────────────────────────

duz = metin.tts_hazirla("Bugün %20 daha iyi.Yarın 5 dk sürer")
kontrol("Yüzde okunur hâle geliyor", "yüzde 20" in duz, duz)
kontrol("Kısaltma açılıyor", "dakika" in duz, duz)
kontrol("Noktalamadan sonra boşluk var", ".Yarın" not in duz, duz)
kontrol("Cümle noktalamayla bitiyor", duz.endswith("."), duz)

# ── Senaryo denetimi ────────────────────────────────────────

kontrol(
    "Temiz senaryo geçiyor",
    metin.senaryo_kontrol(
        [
            "Yay ve Akrep gerçekten uyumsuz mu?",
            "İlk bakışta öyle görünüyor.",
            "Ama uyum tablosu 63 veriyor.",
            "Astrova'da ikinizin haritasını karşılaştırabilirsin.",
        ]
    )
    == [],
)
kontrol(
    "Çağrısız senaryo takılıyor",
    any(
        "çağrı" in sorun.lower()
        for sorun in metin.senaryo_kontrol(["Bir.", "İki.", "Üç.", "Dört."])
    ),
)
kontrol(
    "Tık tuzağı yakalanıyor",
    any(
        "tuzağı" in sorun
        for sorun in metin.senaryo_kontrol(
            ["Bunu kimse bilmiyor.", "İki.", "Üç.", "Astrova'ya bak."]
        )
    ),
)

# ── Altyazı bölümlemesi ─────────────────────────────────────

bolumler = altyazi.bolumle(
    _zamanla("İlk bakışta öyle görünüyor: ateş elementi ile su elementi aynı hızda ilerlemiyor.")
)
kontrol("Öbeklere bölünüyor", len(bolumler) >= 2, str(len(bolumler)))
kontrol(
    "Hiçbir öbek tek kelime değil",
    all(len(b.kelimeler) > 1 for b in bolumler),
    " | ".join(b.metin for b in bolumler),
)
kontrol(
    "Öbek uzunluğu tavanı aşmıyor",
    all(len(b.metin) <= altyazi.EN_FAZLA_HARF for b in bolumler),
    " | ".join(f"{len(b.metin)}" for b in bolumler),
)
kontrol(
    "Öbekler sırayla ve boşluksuz",
    all(bolumler[i].bit <= bolumler[i + 1].bas + 0.001 for i in range(len(bolumler) - 1)),
)
kontrol(
    "Kelimeler kaybolmuyor",
    " ".join(b.metin for b in bolumler)
    == "İlk bakışta öyle görünüyor: ateş elementi ile su elementi aynı hızda ilerlemiyor.",
)
kontrol("Boş girdi boş çıktı veriyor", altyazi.bolumle([]) == [])

# ── Güvenli alan ────────────────────────────────────────────

kontrol(
    "Yazı sağ sütunun altına girmiyor",
    KENAR + YAZI_GENISLIGI <= GENISLIK - 160,
    f"{KENAR + YAZI_GENISLIGI}",
)
kontrol(
    "Altyazı alt arayüzün üstünde kalıyor",
    ALTYAZI_TABAN <= YUKSEKLIK - 430,
    f"{ALTYAZI_TABAN}",
)

# ── Burç sembolleri ─────────────────────────────────────────

kontrol("On iki sembol tanımlı", len(burc_simge.TARIFLER) == 12, str(len(burc_simge.TARIFLER)))
kontrol(
    "Türkçe adların hepsi eşleşiyor",
    all(v in burc_simge.TARIFLER for v in burc_simge.TURKCE_ANAHTAR.values()),
)
for ad in burc_simge.TARIFLER:
    sprite = burc_simge.simge(ad, 120, (100, 200, 255))
    dolu = sprite.getchannel("A").getbbox()
    kontrol(f"{ad} sembolü çiziliyor", dolu is not None and sprite.width > 0)

kontrol(
    "Türkçe ad ile site anahtarı aynı sembolü veriyor",
    burc_simge.simge("Başak", 100, (0, 255, 255)).tobytes()
    == burc_simge.simge("virgo", 100, (0, 255, 255)).tobytes(),
)

# ── Görsel çeşitliliği ──────────────────────────────────────
#
# Yayınlanan ilk videoda altı sahnenin dördü aynı görseli çiziyordu: yirmi
# saniye boyunca aynı burç sembolü, aynı çemberde. Ses değişiyor, ekran
# değişmiyor ve izleyici için ortada tek bir kare var.

from sosyal.icerik import EN_FAZLA_TEKRAR, Sahne, gorselleri_cesitle  # noqa: E402


def _kur(gorseller, burclar=("sagittarius",), sayi=""):
    return [
        Sahne(konusma="Bir cümle.", gorsel=g, burclar=burclar, sayi=sayi)
        for g in gorseller
    ]


for ad, gorseller, burclar in (
    ("tek burç", ["tek", "enerji", "tek", "tek", "takimyildizi", "tek"], ("sagittarius",)),
    ("uyum", ["ikili", "ikili", "sayi", "ikili", "takimyildizi", "ikili"], ("sagittarius", "scorpio")),
    ("hepsi aynı", ["cark"] * 6, ("leo",)),
):
    sonuc = [x.gorsel for x in gorselleri_cesitle(_kur(gorseller, burclar, "63"))]

    kontrol(
        f"{ad}: arka arkaya aynı görsel yok",
        all(a != b for a, b in zip(sonuc, sonuc[1:])),
        " ".join(sonuc),
    )
    kontrol(
        f"{ad}: hiçbir görsel {EN_FAZLA_TEKRAR}'den fazla değil",
        all(sonuc.count(g) <= EN_FAZLA_TEKRAR for g in set(sonuc)),
        " ".join(sonuc),
    )
    kontrol(
        f"{ad}: en az üç farklı görsel",
        len(set(sonuc)) >= 3,
        " ".join(sonuc),
    )

# Kanca sahnesi kapak karesini belirliyor; değiştirilmemeli.
ilk = _kur(["ikili", "ikili", "ikili"], ("leo", "aries"))
kontrol("Kanca sahnesinin görseli korunuyor", gorselleri_cesitle(ilk)[0].gorsel == "ikili")

# Veri olmayan bir kurulum atanmamalı: burçsuz sahneye "ikili" ya da sayısız
# sahneye "sayi" atanırsa ekranda boş bir kurulum kalıyor.
burcsuz = _kur(["cark"] * 5, ())
for sahne in gorselleri_cesitle(burcsuz):
    kontrol(
        "Burçsuz sahneye burç isteyen görsel atanmıyor",
        sahne.gorsel not in ("ikili", "tek", "element"),
        sahne.gorsel,
    )
    kontrol("Sayısız sahneye sayı kurulumu atanmıyor", sahne.gorsel != "sayi", sahne.gorsel)

# ── Sade dil ────────────────────────────────────────────────
#
# Videoyu astroloji bilen biri değil, akışta karşısına çıkan herkes izliyor.

kontrol(
    "Ağır kalıp sadeleşiyor",
    # Türkçe küçültme: `.lower()` "İ" harfini birleşik noktayla çeviriyor ve
    # arama tutmuyor. Bu tam olarak metin.kucult'un var olma sebebi.
    "iş hayatında" in metin.kucult(metin.sadelestir("Kariyer alanında hareketlilik var.")),
    metin.sadelestir("Kariyer alanında hareketlilik var."),
)
kontrol(
    "Cümle başındaki büyük harf korunuyor",
    metin.sadelestir("Kariyer alanında hareketlilik var.")[0].isupper(),
    metin.sadelestir("Kariyer alanında hareketlilik var."),
)
kontrol(
    "Sade cümle ağır cümleden düşük puan alıyor",
    metin.agirlik("Bugün acele etme, sakin kal.")
    < metin.agirlik("Merkür retrograd transit konjonksiyon etkisiyle kozmik frekans değişiyor."),
)
kontrol(
    "Sadeleştirme anlamı olmayan bir metne dokunmuyor",
    metin.sadelestir("Bugün sakin kal.") == "Bugün sakin kal.",
)

# ── Anlatım hızı ────────────────────────────────────────────
#
# Yayınlanan videoda ölçülen tempo dakikada ~142 kelimeydi. Türkçe kelimeler
# uzun ve bu tempoda cümlenin sonu, başı anlaşılmadan geliyor.

from sosyal.ayar import ayarlari_oku  # noqa: E402

_ayar = ayarlari_oku()
kontrol(
    "edge-tts hızı hızlandırmıyor",
    not _ayar.ses_hizi.startswith("+"),
    _ayar.ses_hizi,
)
kontrol(
    "ElevenLabs hızı 1.0'ın altında",
    _ayar.elevenlabs_hiz < 1.0,
    str(_ayar.elevenlabs_hiz),
)
kontrol(
    "ElevenLabs hızı geçerli aralıkta",
    0.7 <= _ayar.elevenlabs_hiz <= 1.2,
    str(_ayar.elevenlabs_hiz),
)

# ── Örnek veri ──────────────────────────────────────────────
#
# Aşağıdaki denetimler senaryo motorunu, kimliği ve deney seçimini ağa
# çıkmadan çalıştırıyor. Veri sitenin `/api/social/today` cevabının aynı
# biçimde küçültülmüş hâli: alan adları birebir aynı, çünkü testin
# yakalaması gereken hataların çoğu alan adı hatası.

ORNEK = {
    "date": "2026-09-01",
    "dateTr": "1 Eylül 2026, Salı",
    "format": "burc_uyumu",
    "site": "https://astro-va.com",
    "signs": [
        {
            "sign": "capricorn", "nameTr": "Oğlak", "element": "Toprak",
            "traitSummary": "Oğlak burcu hedef, sorumluluk ve uzun vadeli başarı odağıyla tanınır.",
            "headline": "Oğlak Burcu Günlük Yorum", "mood": "Düşünceli",
            "summary": "Bugünün ritmi yavaş ama sağlam; bu sana yarıyor.",
            "advice": "Bugün tek bir şeyi tam yapmak, üç şeyi yarım bırakmaktan iyi.",
            "url": "https://astro-va.com/horoscope/daily/capricorn",
        },
        {
            "sign": "aries", "nameTr": "Koç", "element": "Ateş",
            "traitSummary": "Koç burcu hızlı karar alır, başlangıç enerjisi yüksektir ve doğrudan ilerlemeyi sever.",
            "headline": "Koç Burcu Günlük Yorum", "mood": "Düşünceli",
            "summary": "Gün, harekete geçmek isteyen bir enerjiyle açılıyor.",
            "advice": "Bir karar seni yoruyorsa, muhtemelen henüz yeterli bilgin yok.",
            "url": "https://astro-va.com/horoscope/daily/aries",
        },
        {
            "sign": "gemini", "nameTr": "İkizler", "element": "Hava",
            "traitSummary": "İkizler burcu meraklı, sosyal ve iletişimde hızlıdır; farklı fikirleri kolayca bağlar.",
            "headline": "İkizler Burcu Günlük Yorum", "mood": "Düşünceli",
            "summary": "Bugün bağlantı kurmak, tek başına düşünmekten daha verimli.",
            "advice": "Söylemek istediğin şeyi ertelemeden, ama sakinken söyle.",
            "url": "https://astro-va.com/horoscope/daily/gemini",
        },
        {
            "sign": "pisces", "nameTr": "Balık", "element": "Su",
            "traitSummary": "Balık burcu sezgisel, empatik ve yaratıcı yönü yüksek bir duygusal derinlik taşır.",
            "headline": "Balık Burcu Günlük Yorum", "mood": "Sakin",
            "summary": "Bugün sezgilerin, planlarından daha isabetli.",
            "advice": "Bugün hayır demek, sonra pişman olmaktan kolay.",
            "url": "https://astro-va.com/horoscope/daily/pisces",
        },
    ],
    "focus": {"sign": "capricorn", "nameTr": "Oğlak"},
    "pair": {
        "a": "capricorn", "aNameTr": "Oğlak", "b": "aries", "bNameTr": "Koç",
        "score": 59,
        "summary": "Oğlak ve Koç arasındaki ilişki 59 puanlık bir uyum tablosu çiziyor.",
        "sections": [
            {"heading": "Genel uyum", "body": "Ateş hızlanmak, toprak sağlamlaştırmak ister."},
            {"heading": "Aşk ve duygusal bağ", "body": "Oğlak tarafında ciddiyet, Koç tarafında netlik arayışı var."},
            {"heading": "İletişim", "body": "Oğlak burcunu Satürn, Koç burcunu Mars yönetir."},
        ],
        "url": "https://astro-va.com/compatibility/capricorn/aries",
    },
    "links": {
        "natal": "https://astro-va.com/dogum-haritasi",
        "rising": "https://astro-va.com/yukselen-burc-hesaplama",
        "synastry": "https://astro-va.com/iliski-raporu",
        "daily": "https://astro-va.com/horoscope",
    },
}

# ── Senaryo motoru: dokuz format, üç uzunluk ────────────────

from sosyal.cagri import SITE  # noqa: E402
from sosyal.icerik import (  # noqa: E402
    CAGRI,
    KANCA,
    URETICILER,
    Baglam,
    gun_sayisi,
    gunun_gonderisi,
)
from sosyal.kalite import senaryo_denetle  # noqa: E402
from sosyal.kanca import BANKA, klise_mi  # noqa: E402

_tohum = gun_sayisi(ORNEK["date"])
_uretilenler = {}

for _format in URETICILER:
    for _uzunluk in ("kisa", "orta", "uzun"):
        for _kayma in range(4):
            _ctx = Baglam(
                tarih=ORNEK["date"],
                slot=1 + _kayma % 3,
                tohum=_tohum + _kayma,
                uzunluk=_uzunluk,
                aciklama_varyanti=("baglam", "merak", "fayda")[_kayma % 3],
            )
            try:
                _g = gunun_gonderisi(ORNEK, _format, ctx=_ctx)
            except ValueError:
                # Veriye bağlı formatlar kurulamayabiliyor; planlayıcı bunu
                # eliyor. Kurulamamak bir hata değil, sessizce bozuk bir
                # senaryo üretmek hata.
                continue
            _uretilenler[(_format, _uzunluk, _kayma)] = _g

            kontrol(
                f"{_format}/{_uzunluk}: senaryo denetimden geçiyor",
                metin.senaryo_kontrol(_g.sahne_metinleri, _g.cagri_turu) == [],
                str(metin.senaryo_kontrol(_g.sahne_metinleri, _g.cagri_turu)),
            )
            kontrol(
                f"{_format}/{_uzunluk}: kurgu denetimi temiz",
                senaryo_denetle(_g) == [],
                str(senaryo_denetle(_g)),
            )

# Yukarıdaki döngü her formatın **seçilen** kancasını deniyor; bankadaki
# diğerleri hiç kurulmuyor. Oysa bozuk kanca tam olarak orada saklanıyor:
# cümlesi bir sahnenin kelimelerini önden harcayan bir kanca, o kanca sıraya
# gelene kadar sessiz duruyor ve geldiği gün format üretim anında düşüyor.
# Dört kanca (uyum-sasirtan, yuk-sasirtan, yuk-karsilastirma,
# nat-karsilastirma) tam bu yüzden aylarca bozuk kaldı. Aşağıdaki tarama her
# kancayı sırayla zorluyor: diğerleri "kullanılmış" işaretlenince seçim ona
# düşüyor.
_bozuk_kancalar: list[str] = []
for _format in URETICILER:
    for _kanca in BANKA.get(_format, ()):
        _kullanilmis_hepsi = {
            k.kimlik: "2026-08-30" for k in BANKA[_format] if k.kimlik != _kanca.kimlik
        }
        for _uzunluk in ("kisa", "orta", "uzun"):
            try:
                _g = gunun_gonderisi(
                    ORNEK, _format,
                    ctx=Baglam(
                        tarih=ORNEK["date"], tohum=_tohum, uzunluk=_uzunluk,
                        kullanilmis_kanca=_kullanilmis_hepsi,
                    ),
                )
            except ValueError:
                continue
            if _g.kanca_kimlik != _kanca.kimlik:
                # Kanca bu veriyle kurulamıyor (alanları dolmuyor); planlayıcı
                # da onu seçemeyeceği için sorun değil.
                continue
            _sorunlar = metin.senaryo_kontrol(_g.sahne_metinleri, _g.cagri_turu)
            if _sorunlar:
                _bozuk_kancalar.append(f"{_format}/{_kanca.kimlik}/{_uzunluk}: {_sorunlar}")
kontrol(
    "Bankadaki her kanca temiz senaryo üretiyor",
    not _bozuk_kancalar,
    "; ".join(_bozuk_kancalar[:3]),
)

kontrol("Dokuz format tanımlı", len(URETICILER) == 9, str(len(URETICILER)))
kontrol(
    "Her format en az dört kanca taşıyor",
    all(len(BANKA.get(f, ())) >= 4 for f in URETICILER),
    str({f: len(BANKA.get(f, ())) for f in URETICILER}),
)
kontrol(
    "Kanca kimlikleri benzersiz",
    len({k.kimlik for kancalar in BANKA.values() for k in kancalar})
    == sum(len(v) for v in BANKA.values()),
)
kontrol(
    "Hiçbir kanca yorulmuş kalıpla başlamıyor",
    all(not klise_mi(k.kalip) for kancalar in BANKA.values() for k in kancalar),
)
# Somut kanca: ilk cümlede ada gelen bir özne geçiren kanca. İlk sekiz
# videoda kancasında burç adı geçen dördü 1035–5082 izlenme aldı, geçmeyen
# dördü 123–498'de kaldı — iki küme çakışmıyor. `kanca_sec` somut adayı
# öne alıyor ama bunu yapabilmesi için her bankada en az bir tane olması
# gerekiyor; olmayan bir formatta kural sessizce devre dışı kalır.
_somutsuz = sorted(f for f in URETICILER if not any(k.somut for k in BANKA.get(f, ())))
kontrol(
    "Her formatta en az bir somut kanca var",
    not _somutsuz,
    str(_somutsuz),
)
# Taze somut varken soyut seçilmiyor.
_somut_secim = {
    f: gunun_gonderisi(
        ORNEK, f, ctx=Baglam(tarih=ORNEK["date"], tohum=gun_sayisi(ORNEK["date"]))
    ).kanca_kimlik
    for f in ("yukselen", "dogum_haritasi", "mit_vs_gercek", "mini_test")
}
_kanca_somut = {k.kimlik: k.somut for kancalar in BANKA.values() for k in kancalar}
kontrol(
    "Kullanılmamışken somut kanca seçiliyor",
    all(_kanca_somut.get(kimlik) for kimlik in _somut_secim.values()),
    str(_somut_secim),
)
# Ama somutluk tekrar yasağını ezmiyor: bütün somutlar son üç haftada
# kullanıldıysa taze soyut kanca tercih ediliyor.
_somut_kullanilmis = {
    k.kimlik: "2026-08-30" for k in BANKA["yukselen"] if k.somut
}
_soyut_secim = gunun_gonderisi(
    ORNEK, "yukselen",
    ctx=Baglam(
        tarih=ORNEK["date"], tohum=gun_sayisi(ORNEK["date"]),
        kullanilmis_kanca=_somut_kullanilmis,
    ),
).kanca_kimlik
kontrol(
    "Somutların hepsi kullanılmışsa taze soyuta düşülüyor",
    _soyut_secim not in _somut_kullanilmis,
    _soyut_secim,
)

# Uzunluk gerçekten değişiyor: "kısa" ile "uzun" aynı sahne sayısını
# veriyorsa uzunluk bir varyant değil, bir isim.
_uzun_sahne = {
    f: (
        len(_uretilenler[(f, "kisa", 0)].sahneler),
        len(_uretilenler[(f, "uzun", 0)].sahneler),
    )
    for f in URETICILER
    if (f, "kisa", 0) in _uretilenler and (f, "uzun", 0) in _uretilenler
}
kontrol(
    "Kısa videolar uzunlardan az sahneli",
    all(kisa <= uzun for kisa, uzun in _uzun_sahne.values())
    and any(kisa < uzun for kisa, uzun in _uzun_sahne.values()),
    str(_uzun_sahne),
)

# ── Kanca ve çağrı: hikâyenin iki ucu ───────────────────────

for (_format, _uzunluk, _kayma), _g in _uretilenler.items():
    if _uzunluk != "orta":
        continue
    kontrol(f"{_format}: ilk sahne kanca", _g.sahneler[0].tur == KANCA)
    kontrol(
        f"{_format}: tek çağrı ve sonda",
        [i for i, s in enumerate(_g.sahneler) if s.tur == CAGRI] == [len(_g.sahneler) - 1],
    )
    kontrol(f"{_format}: kanca kimliği kayıtlı", bool(_g.kanca_kimlik))
    kontrol(f"{_format}: hedef nesnesi var", _g.hedef_nesnesi is not None)

# Aynı gün üç ayrı slot üç ayrı kanca kullanıyor: tohum slota bağlı.
_kancalar = {
    gunun_gonderisi(
        ORNEK, "tek_burc",
        ctx=Baglam(tarih=ORNEK["date"], slot=s, tohum=_tohum + s),
    ).kanca_kimlik
    for s in (1, 2, 3)
}
kontrol("Slotlar farklı kanca seçiyor", len(_kancalar) >= 2, str(_kancalar))

# Kullanılmış kanca yeniden seçilmiyor.
_kullanilmis = {k.kimlik: "2026-08-30" for k in BANKA["yukselen"][:-1]}
_secim = gunun_gonderisi(
    ORNEK, "yukselen",
    ctx=Baglam(
        tarih=ORNEK["date"], tohum=_tohum, kullanilmis_kanca=_kullanilmis
    ),
).kanca_kimlik
kontrol(
    "Son üç haftada kullanılan kanca atlanıyor",
    _secim not in _kullanilmis,
    _secim,
)

# ── Açıklama videonun tekrarı değil ─────────────────────────

for (_format, _uzunluk, _kayma), _g in _uretilenler.items():
    if _uzunluk != "orta" or _kayma:
        continue
    _sahne_kokleri = set()
    for _c in _g.sahne_metinleri:
        _sahne_kokleri |= metin.imza(_c)
    # Açıklamanın ilk paragrafı: videoda söylenenin kopyası olmamalı.
    _ilk = _g.aciklama.split("\n\n")[0]
    _ortak = metin.imza(_ilk) & _sahne_kokleri
    _oran = len(_ortak) / max(1, len(metin.imza(_ilk)))
    kontrol(
        f"{_format}: açıklama videonun kopyası değil",
        _oran < 0.66,
        f"%{_oran * 100:.0f}",
    )
    kontrol(
        f"{_format}: açıklamada tam adres var",
        _g.hedef_nesnesi.yazili in _g.aciklama,
    )
    kontrol(
        f"{_format}: etiket sayısı makul",
        4 <= len(_g.etiketler) <= 12,
        str(len(_g.etiketler)),
    )

# ── Kimlik ve UTM ───────────────────────────────────────────

from sosyal.kimlik import (  # noqa: E402
    KAMPANYA,
    icerik_kimligi,
    kimlik_kur,
    utm_ekle,
    uzunluk_kademesi,
)

kontrol(
    "İçerik kimliği tarih ve slottan türüyor",
    icerik_kimligi("2026-09-01", 2) == "ig_20260901_s02",
    icerik_kimligi("2026-09-01", 2),
)
kontrol(
    "Aynı gün üç slot üç ayrı kimlik veriyor",
    len({icerik_kimligi("2026-09-01", s) for s in (1, 2, 3)}) == 3,
)
kontrol(
    "Kimlik yeniden üretimde değişmiyor",
    icerik_kimligi("2026-09-01", 1) == icerik_kimligi("2026-09-01", 1),
)

_utm = utm_ekle(
    "https://astro-va.com/compatibility/capricorn/aries?x=1",
    icerik_id="ig_20260901_s02",
    format_="burc_uyumu",
)
for _alan in ("utm_source=instagram", "utm_medium=reels", f"utm_campaign={KAMPANYA}",
              "utm_content=ig_20260901_s02", "utm_term=burc_uyumu"):
    kontrol(f"UTM alanı: {_alan}", _alan in _utm, _utm)
kontrol("Var olan sorgu korunuyor", "x=1" in _utm, _utm)
kontrol("Yol bozulmuyor", "/compatibility/capricorn/aries?" in _utm, _utm)

kontrol("Uzunluk kademesi: kısa", uzunluk_kademesi(18) == "kisa")
kontrol("Uzunluk kademesi: orta", uzunluk_kademesi(28) == "orta")
kontrol("Uzunluk kademesi: uzun", uzunluk_kademesi(40) == "uzun")

# Kimlik sözlüğü eksiksiz: ölçüm tarafı bu alanları arıyor.
_g = _uretilenler[("burc_uyumu", "orta", 0)]
_k = kimlik_kur(
    tarih=_g.tarih, slot=2, format_=_g.format, konu=_g.konu, amac=_g.amac,
    hedef=_g.hedef_nesnesi,
    varyantlar={
        "kanca": _g.kanca_kimlik, "kanca_kategori": _g.kanca_kategori,
        "cagri": _g.cagri_kimlik, "aciklama": _g.aciklama_varyanti,
        "gorsel": _g.gorsel_varyanti, "uzunluk": _g.uzunluk,
    },
)
_sozluk = _k.sozluk()
for _alan in (
    "content_id", "date", "slot", "format", "topic", "intent", "destination",
    "destination_url", "tracked_url", "hook_variant", "hook_category",
    "cta_variant", "caption_variant", "visual_variant", "length_bucket",
    "experiment_id", "campaign", "platform", "source", "medium",
):
    kontrol(f"Kimlik alanı: {_alan}", _alan in _sozluk and _sozluk[_alan] != "", str(_sozluk.get(_alan)))
kontrol(
    "Ölçümlü adres kimliği taşıyor",
    _sozluk["content_id"] in _sozluk["tracked_url"],
    _sozluk["tracked_url"],
)
kontrol(
    "Deney kimliği okunabilir",
    "kanca=" in _sozluk["experiment_id"],
    _sozluk["experiment_id"],
)

# ── Hedef: her format sitede var olan bir yola gidiyor ──────

# Sitede gerçekten bulunan yollar (astrova-web app/(public) altındaki
# sayfalar). Burada olmayan bir yol üretilirse video, olmayan bir sayfaya
# gönderiyor demektir.
SITE_YOLLARI = {
    "/horoscope", "/dogum-haritasi", "/yukselen-burc-hesaplama",
    "/iliski-raporu", "/compatibility",
}
for (_format, _uzunluk, _kayma), _g in _uretilenler.items():
    if _uzunluk != "orta" or _kayma:
        continue
    _yol = _g.hedef_nesnesi.yol
    _gecerli = _yol in SITE_YOLLARI or _yol.startswith(
        ("/horoscope/daily/", "/compatibility/")
    )
    kontrol(f"{_format}: hedef sitede var olan bir yol", _gecerli, _yol)
    kontrol(
        f"{_format}: konuşulan adres ekrana sığacak kadar kısa",
        len(_g.hedef_nesnesi.kisa) <= 16,
        _g.hedef_nesnesi.kisa,
    )

# ── Amaç dengesi ve deney seçimi ────────────────────────────

from sosyal.deney import EN_AZ_ORNEK, amac_dengesi, sec  # noqa: E402
from sosyal.kimlik import OBEKLER  # noqa: E402

kontrol(
    "Amaç dengesi üç öbeği de veriyor",
    set(amac_dengesi([], OBEKLER)) == set(OBEKLER),
)
kontrol(
    "Son günlerde çok kullanılan öbek sona düşüyor",
    amac_dengesi(["conversion", "traffic", "conversion"], OBEKLER)[-1] == "urun",
    str(amac_dengesi(["conversion", "traffic", "conversion"], OBEKLER)),
)

_bos = sec(["a", "b", "c"], [], 1)
kontrol("Denenmemiş varyant keşifle seçiliyor", _bos.kesif and _bos.deger in "abc", _bos.sebep)
kontrol("Seçimin sebebi yazılı", bool(_bos.sebep))

_ozet = [
    {"deger": "a", "ornek": 10, "platform": 0.9, "is": None, "yeterli": True, "son": ""},
    {"deger": "b", "ornek": 10, "platform": 0.2, "is": None, "yeterli": True, "son": ""},
]
# Tohum 3'e bölünüyorsa keşif; bölünmüyorsa kazanan.
kontrol("Kazanan sömürüde seçiliyor", sec(["a", "b"], _ozet, 1).deger == "a", sec(["a", "b"], _ozet, 1).sebep)
kontrol("Kazananın sebebi skoru söylüyor", "kazanan" in sec(["a", "b"], _ozet, 1).sebep)
kontrol("Her üç seçimden biri keşif", sec(["a", "b"], _ozet, 3).kesif)
kontrol(
    "Az örnekli varyant kazanan ilan edilmiyor",
    sec(
        ["a", "b"],
        [
            {"deger": "a", "ornek": 1, "platform": 9.0, "is": None, "yeterli": False, "son": ""},
            {"deger": "b", "ornek": 1, "platform": 0.1, "is": None, "yeterli": False, "son": ""},
        ],
        1,
    ).kesif,
)
_is_ozet = [
    {"deger": "a", "ornek": 5, "platform": 0.9, "is": 1.0, "yeterli": True, "son": ""},
    {"deger": "b", "ornek": 5, "platform": 0.1, "is": 9.0, "yeterli": True, "son": ""},
]
kontrol(
    "İş skoru platform skorunun önünde",
    sec(["a", "b"], _is_ozet, 1).deger == "b",
    sec(["a", "b"], _is_ozet, 1).sebep,
)
kontrol("En az örnek eşiği tanımlı", EN_AZ_ORNEK >= 3)

# ── Performans defteri ──────────────────────────────────────

import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

from sosyal.performans import PerformansDefteri  # noqa: E402

_gecici = Path(tempfile.mkdtemp())
_defter = PerformansDefteri(_gecici / "performans.json")
_defter.kayitlar = {
    "ig_20260801_s01": {
        "content_id": "ig_20260801_s01", "tarih": "2026-08-01",
        "kimlik": {"hook_category": "celiski", "intent": "reach", "duration_s": 28.0},
        "olculer": {"reach": 1000, "shares": 20, "saved": 30, "comments": 10, "likes": 100,
                    "ig_reels_avg_watch_time": 14000},
    },
    "ig_20260802_s01": {
        "content_id": "ig_20260802_s01", "tarih": "2026-08-02",
        "kimlik": {"hook_category": "merak", "intent": "reach", "duration_s": 28.0},
        "olculer": {"reach": 1000, "shares": 1, "saved": 2, "comments": 1, "likes": 50},
    },
}
_ozet_kanca = _defter.ozet("hook_category", "reach", en_az_ornek=1)
kontrol("Özet varyant başına satır veriyor", len(_ozet_kanca) == 2, str(_ozet_kanca))
kontrol(
    "Çok paylaşılan varyant öne çıkıyor",
    _ozet_kanca[0]["deger"] == "celiski",
    str(_ozet_kanca),
)
kontrol(
    "Site verisi yokken iş skoru None",
    all(s["is"] is None for s in _ozet_kanca),
)
kontrol(
    "Başka amaçtaki videolar karşılaştırmaya girmiyor",
    _defter.ozet("hook_category", "conversion") == [],
)
# Kimlik katmanından önce yayımlanmış kayıtlarda format üst düzeyde duruyor.
_defter.kayitlar["ig_medya_1"] = {
    "content_id": "ig_medya_1", "tarih": "2026-07-01", "format": "yukselen",
    "olculer": {"reach": 500, "shares": 5, "saved": 5, "comments": 2, "likes": 30},
}
kontrol(
    "Eski kayıtlar format karşılaştırmasına giriyor",
    any(s["deger"] == "yukselen" for s in _defter.ozet("format", en_az_ornek=1)),
    str(_defter.ozet("format", en_az_ornek=1)),
)
kontrol(
    "Amacı bilinmeyen eski kayıt amaç kırılımına girmiyor",
    all(s["deger"] != "yukselen" for s in _defter.ozet("format", "reach", en_az_ornek=1)),
)

kontrol(
    "Erişimi sıfır olan video skoru bozmuyor",
    PerformansDefteri.platform_skoru({"olculer": {"reach": 0, "shares": 5}}) == 0.0,
)

# Site ölçüleri birleşiyor ve iş skoru öne geçiyor.
(_gecici / "site.json").write_text(
    '{"ig_20260802_s01": {"oturum": 40, "hesaplama": 5, "satis": 1}}', encoding="utf-8"
)
_defter.site_olculerini_al(_gecici / "site.json")
_ozet_kanca = _defter.ozet("hook_category", "reach", en_az_ornek=1)
kontrol(
    "Site verisi olan varyant öne geçiyor",
    _ozet_kanca[0]["deger"] == "merak",
    str(_ozet_kanca),
)

# ── Hafıza: varyant geçmişi ─────────────────────────────────

from sosyal.hafiza import Hafiza  # noqa: E402

_hafiza = Hafiza(_gecici / "gecmis.json")
_hafiza.kaydet(
    "2026-08-30", "yukselen", "yukselen", "Yükselen burç",
    ["Bir cümle.", "İki cümle."], "123",
    {"content_id": "ig_20260830_s01", "hook_variant": "yuk-sorun",
     "cta_variant": "yuk-hesapla", "intent": "traffic"},
)
kontrol(
    "Yayımlanan kimlik hafızaya yazılıyor",
    _hafiza.kullanilmis("hook_variant", "2026-09-01") == {"yuk-sorun": "2026-08-30"},
    str(_hafiza.kullanilmis("hook_variant", "2026-09-01")),
)
kontrol(
    "Pencerenin dışındaki varyant unutuluyor",
    _hafiza.kullanilmis("hook_variant", "2026-10-15") == {},
)
kontrol(
    "Son amaçlar okunuyor",
    _hafiza.son_amaclar("2026-09-01") == ["traffic"],
    str(_hafiza.son_amaclar("2026-09-01")),
)
kontrol(
    "Aynı format aynı gün iki kez paylaşılmıyor",
    _hafiza.paylasildi_mi("2026-08-30", "yukselen") == "123",
)

# ── Yorum fırsatları ────────────────────────────────────────

from sosyal.yorumlar import ETKI_ESIGI, onerilen_formatlar  # noqa: E402

_daraltilmis, _sebep = onerilen_formatlar(
    {"iliski": ETKI_ESIGI + 2, "gunluk": 1}, ["yukselen", "burc_uyumu", "tek_burc"]
)
kontrol("Yorum fırsatı aday listesini daraltıyor", _daraltilmis == ["burc_uyumu"], str(_daraltilmis))
kontrol("Daraltmanın sebebi yazılı", "yorumlar" in _sebep, _sebep)
kontrol(
    "Eşiğin altındaki tema plana karışmıyor",
    onerilen_formatlar({"iliski": 1}, ["yukselen"])[0] == ["yukselen"],
)
kontrol(
    "Uygun format yoksa liste değişmiyor",
    onerilen_formatlar({"iliski": 9}, ["yukselen"])[0] == ["yukselen"],
)

# ── GA4 dışa aktarımı ───────────────────────────────────────
#
# İş ölçüsü platform ölçüsünün önünde geliyor; o yüzden bu dosyanın yanlış
# okunması, sistemin yanlış varyantı kazanan ilan etmesi demek.

from sosyal.performans import ga4_csv_oku, site_olculerini_birlestir  # noqa: E402

_csv = _gecici / "ga4.csv"
_csv.write_text(
    "# ----------------------------------------\n"
    "# All Users\n"
    "\n"
    "Manual ad content,Sessions,Engaged sessions,Purchases\n"
    "ig_20260901_s02,1.240,880,3\n"
    "ig_20260901_s01,96,70,0\n"
    "(not set),4.512,3.001,12\n"
    "\n"
    "# ----------------------------------------\n",
    encoding="utf-8",
)
_veri, _taninan = ga4_csv_oku(_csv)
kontrol(
    "GA4 CSV: yalnızca içerik kimlikleri alınıyor",
    set(_veri) == {"ig_20260901_s02", "ig_20260901_s01"},
    str(set(_veri)),
)
kontrol(
    "GA4 CSV: binlik ayıracı çözülüyor",
    _veri["ig_20260901_s02"]["oturum"] == 1240.0,
    str(_veri["ig_20260901_s02"]),
)
kontrol("GA4 CSV: satın alma sütunu tanınıyor", _veri["ig_20260901_s02"]["satis"] == 3.0)
kontrol(
    "GA4 CSV: benzer başlık asıl sütunu ezmiyor",
    _veri["ig_20260901_s02"]["engaged_sessions"] == 880.0,
)
kontrol(
    "GA4 CSV: tanınan sütunlar bildiriliyor",
    set(_taninan) == {"oturum", "satis"},
    str(_taninan),
)

# Türkçe arayüz, noktalı virgül ayıracı.
_csv_tr = _gecici / "ga4-tr.csv"
_csv_tr.write_text(
    "# Tüm Kullanıcılar\n"
    "\n"
    "Manuel reklam içeriği;Oturumlar;Kullanıcı sayısı;Satın alma\n"
    "ig_20260830_s03;312;280;1\n",
    encoding="utf-8",
)
_veri_tr, _taninan_tr = ga4_csv_oku(_csv_tr)
kontrol(
    "GA4 CSV: Türkçe başlıklar tanınıyor",
    set(_taninan_tr) == {"oturum", "kullanici", "satis"},
    str(_taninan_tr),
)
kontrol(
    "GA4 CSV: noktalı virgül ayıracı okunuyor",
    _veri_tr["ig_20260830_s03"]["oturum"] == 312.0,
)

# Kimlik sütunu hiç yoksa sessizce boş dönüyor — çağıran taraf uyarıyor.
_bos_csv = _gecici / "bos.csv"
_bos_csv.write_text("Sayfa,Oturum\n/anasayfa,10\n", encoding="utf-8")
kontrol("GA4 CSV: kimliksiz dosya boş dönüyor", ga4_csv_oku(_bos_csv) == ({}, []))

# Birleştirme eski kayıtları silmiyor: her dışa aktarım bir tarih aralığı.
_hedef = _gecici / "site-olculeri.json"
site_olculerini_birlestir(_csv, _hedef)
site_olculerini_birlestir(_csv_tr, _hedef)
_birlesik = json.loads(_hedef.read_text(encoding="utf-8"))
kontrol(
    "İkinci dışa aktarım birincisini silmiyor",
    {"ig_20260901_s02", "ig_20260901_s01", "ig_20260830_s03"} <= set(_birlesik),
    str(set(_birlesik)),
)

kontrol(
    "İş skoru satışı en ağır sayıyor",
    PerformansDefteri.is_skoru({"site": {"oturum": 10, "hesaplama": 0, "satis": 1}})
    > PerformansDefteri.is_skoru({"site": {"oturum": 25, "hesaplama": 0, "satis": 0}}),
)
kontrol("Site verisi yoksa iş skoru None", PerformansDefteri.is_skoru({}) is None)


# ── QA kuralları ────────────────────────────────────────────

from sosyal.icerik import Gonderi, Sahne  # noqa: E402

_bozuk = Gonderi(
    format="deneme", tarih="2026-09-01",
    sahneler=[
        Sahne(konusma="Bir cümle.", tur=CAGRI, gorsel="cark"),
        Sahne(konusma="İki cümle.", tur=CAGRI, gorsel="cark"),
    ],
    aciklama="", etiketler=[], hedef="",
)
_sorunlar = senaryo_denetle(_bozuk)
kontrol("İlk sahne kanca değilse yakalanıyor", any("kanca" in s for s in _sorunlar), str(_sorunlar))
kontrol("Birden fazla çağrı yakalanıyor", any("çağrı" in s.lower() for s in _sorunlar), str(_sorunlar))
kontrol("Arka arkaya aynı görsel yakalanıyor", any("görsel" in s for s in _sorunlar), str(_sorunlar))
kontrol("Hedefsiz gönderi yakalanıyor", any("Hedef" in s for s in _sorunlar), str(_sorunlar))

kontrol(
    "Yorum çağrısıyla biten senaryo geçiyor",
    metin.senaryo_kontrol(
        [
            "Güneş burcun sana hiç uymuyorsa sorun sende değil.",
            "Yükselenin doğum saatinden çıkıyor.",
            "İki saatte bir değişiyor.",
            "Sen hangi burçsun? Yoruma yaz.",
        ],
        "yorum",
    ) == [],
)
kontrol(
    "Yorum çağrısı da yoksa takılıyor",
    any(
        "çağrı" in s.lower()
        for s in metin.senaryo_kontrol(
            [
                "Güneş burcun sana hiç uymuyorsa sorun sende değil.",
                "Yükselenin doğum saatinden çıkıyor.",
                "İki saatte bir değişiyor.",
                "Aynı gün doğan iki kişi farklı görünebilir.",
            ],
            "yorum",
        )
    ),
)


# ── Satış atfı ──────────────────────────────────────────────
#
# Bu zincir sessizce bozuluyor: satış sayısı yanlış videoya yazılır ve ay
# sonunda yanlış videoya yatırım yapılır. Hiçbir yerde hata görünmez, yalnızca
# sayılar yanlış olur.

import io as _io  # noqa: E402
import tempfile  # noqa: E402
import urllib.request  # noqa: E402
from contextlib import contextmanager  # noqa: E402
from pathlib import Path  # noqa: E402

from sosyal import performans  # noqa: E402


@contextmanager
def _sahte_cevap(govde: dict):
    """urlopen'i tek bir cevapla değiştirir — test ağa çıkmıyor."""

    class _Cevap:
        def read(self):
            return json.dumps(govde).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    gercek = urllib.request.urlopen
    urllib.request.urlopen = lambda *a, **k: _Cevap()
    try:
        yield
    finally:
        urllib.request.urlopen = gercek


def _gecici_dosya(icerik: dict | None):
    yol = Path(tempfile.mkdtemp()) / "site-olculeri.json"
    if icerik is not None:
        yol.write_text(json.dumps(icerik), encoding="utf-8")
    return yol


# GA4'ten gelen oturum/hesaplama sayıları korunmalı: iki kaynak aynı dosyaya
# yazıyor ve biri diğerini her seferinde ezerse iş skoru hep eksik hesaplanır.
_yol = _gecici_dosya({"ig_20260901_s02": {"oturum": 120, "hesaplama": 14}})
with _sahte_cevap(
    {
        "success": True,
        "data": {
            "hazir": True,
            "kirpildi": False,
            "olculer": {"ig_20260901_s02": {"siparis": 3, "satis": 1, "satis_ilk": 0}},
        },
    }
):
    _adet, _toplam = performans.satislari_cek("https://astro-va.com", "gizli", _yol)

_kayit = json.loads(_yol.read_text(encoding="utf-8"))["ig_20260901_s02"]
kontrol("Satış çekilince GA4 alanları duruyor", _kayit.get("oturum") == 120, str(_kayit))
kontrol("Satış sayısı yazılıyor", _kayit.get("satis") == 1, str(_kayit))
kontrol("Toplam satış doğru sayılıyor", _toplam == 1, str(_toplam))

# Site ölçüsü olan bir kayıt iş skoru üretebilmeli — zincirin varlık sebebi bu.
kontrol(
    "İş skoru artık hesaplanabiliyor",
    performans.PerformansDefteri.is_skoru({"site": _kayit}) is not None,
)
kontrol(
    "Site ölçüsü olmayan video hâlâ bilinmiyor",
    performans.PerformansDefteri.is_skoru({"kimlik": {}}) is None,
)

# Migration çalışmamışsa uç nokta `hazir: false` dönüyor. Sessizce boş yazmak,
# "hiç satış yok" ile "henüz ölçemiyoruz"u aynı şey saymak olurdu.
_hata = ""
with _sahte_cevap({"success": True, "data": {"hazir": False, "not": "migration gerekli"}}):
    try:
        performans.satislari_cek("https://astro-va.com", "gizli", _gecici_dosya(None))
    except RuntimeError as _e:
        _hata = str(_e)
kontrol("Hazır olmayan uç nokta hata veriyor", "migration" in _hata, _hata)

# Anahtarsız çağrı ağa hiç çıkmamalı: yetkisiz istek 401 döner ve sebebi
# kullanıcıya "bilinmeyen hata" diye görünürdü.
_anahtarsiz = ""
try:
    performans.satislari_cek("https://astro-va.com", "", _gecici_dosya(None))
except ValueError as _e:
    _anahtarsiz = str(_e)
kontrol("Anahtarsız çağrı reddediliyor", "ASTROVA_CRON_GIZLI" in _anahtarsiz, _anahtarsiz)


# ── Uygulama / site yönlendirmesi ───────────────────────────
#
# Uygulama yayına girince videoların bir kısmı oraya gönderiyor. Bozulma
# biçimi sessiz: ya hepsi siteye gider (uygulama hiç indirilmez) ya da ürün
# videoları uygulamaya gider (satın alma yolu mağaza indirmesinin arkasına
# saklanır ve gelir düşer). İkisi de kimseye hata vermez.

from sosyal.kimlik import (  # noqa: E402
    DONUSUM, ERISIM, ETKILESIM, KAYDETME, OBEKLER, PAYLASIM, TRAFIK,
    hedef_sec, uygulamaya_mi,
)

MAGAZA = "https://play.google.com/store/apps/details?id=com.astrova.mobile"

# Ürün amaçları her zaman siteye: hesaplayıcı ve ücretli rapor yalnızca orada.
for _amac in (TRAFIK, DONUSUM):
    kontrol(
        f"{_amac} amacı siteye gidiyor",
        all(uygulamaya_mi(_amac, g) is False for g in range(10)),
    )

# Topluluk amaçları her zaman uygulamaya: burç odaları yalnızca orada.
for _amac in (ETKILESIM, KAYDETME):
    kontrol(
        f"{_amac} amacı uygulamaya gidiyor",
        all(uygulamaya_mi(_amac, g) is True for g in range(10)),
    )

# Keşif amaçları kendi doğal çağrısında kalıyor: günün üç videosundan
# ikisini indirme isteğine çevirmek, hesabı reklam panosuna dönüştürürdü.
for _amac in (ERISIM, PAYLASIM):
    kontrol(
        f"{_amac} amacı uygulamaya zorlanmıyor",
        all(uygulamaya_mi(_amac, g) is False for g in range(6)),
    )

# Mağaza adresi yoksa hiçbir video uygulamaya gitmiyor — uygulama daha
# yayında değilken indirilemeyecek bir şeyi anlatmak videoyu boşa harcar.
_veri_yok = {"site": "https://astro-va.com", "uygulama": "", "uygulamaya": True}
kontrol(
    "Mağaza adresi yokken hedef site kalıyor",
    "astro-va.com" in hedef_sec("tek_burc", _veri_yok, {"burc": "leo"}).adres,
)

_veri = {"site": "https://astro-va.com", "uygulama": MAGAZA, "uygulamaya": True}

# Uygun formatlar uygulamaya gidiyor ve videoda alan adı değil uygulamanın
# adı konuşuluyor: kimse bir uygulamayı alan adıyla aramıyor.
_h = hedef_sec("tek_burc", _veri, {"burc": "leo"})
kontrol("Günlük burç videosu uygulamaya gidiyor", _h.anahtar == "uygulama_gunluk", _h.anahtar)
kontrol("Uygulamanın adı konuşuluyor", _h.kisa == "Astrova uygulaması", _h.kisa)
kontrol(
    "Açıklamadaki mağaza adresi çalışır hâlde (paket kimliği duruyor)",
    "play.google.com" in _h.yazili and "id=com.astrova.mobile" in _h.yazili,
    _h.yazili,
)

_ho = hedef_sec("burc_uyumu", _veri)
kontrol("Uyum videosu oda hedefine gidiyor", _ho.anahtar == "uygulama_oda", _ho.anahtar)

# Para getiren formatlar uygulamaya HİÇ yönlendirilemiyor.
#
# Garantiyi sağlayan şey bir format listesi değil, amaç tablosunun kendisi:
# bu üç format yalnızca ürün amaçları taşıyor ve ürün amaçları her zaman
# siteye gidiyor. Test bunu tabloya bakarak doğruluyor — böylece
# FORMAT_AMACLARI bir gün değişirse burası patlıyor.
from sosyal.icerik import FORMAT_AMACLARI  # noqa: E402

for _f in ("dogum_haritasi", "yukselen"):
    kontrol(
        f"{_f} hangi amaçla kurulursa kurulsun siteye gidiyor",
        all(uygulamaya_mi(a, g) is False
            for a in FORMAT_AMACLARI[_f] for g in range(6)),
        str(FORMAT_AMACLARI[_f]),
    )

# Her gün tam olarak bir video uygulamaya, biri siteye.
#
# Planlayıcı günün üç videosunu üç ayrı öbekten seçiyor: ürün öbeği siteye,
# topluluk öbeği uygulamaya. Denge buradan kendiliğinden çıkıyor; ayrıca bir
# sayaç tutulmuyor.
for _obek in OBEKLER:
    for _amac in OBEKLER[_obek]:
        kontrol(
            f"{_obek}/{_amac} hedefi öbeğiyle tutarlı",
            uygulamaya_mi(_amac) is (_obek == "topluluk"),
        )

# Uygulamaya giden videonun sonunda uygulamadan bahsedilmek ZORUNDA.
#
# Bu kural olmadan etkileşim amacı yorum çağrısını seçiyordu: ölçümde hedef
# "uygulama" yazıyor ama izleyici uygulamayı hiç duymuyordu. Sessiz bozulma
# tam olarak bu: eksik olan şey söylenmeyen bir cümle.
from sosyal.cagri import cagri_sec as _cagri_sec_erken  # noqa: E402

_ha = hedef_sec("mini_test", _veri)
for _amac in (ETKILESIM, KAYDETME, ERISIM):
    _c2, _cumle2 = _cagri_sec_erken(_amac, _ha, "mini_test", 1)
    kontrol(
        f"{_amac} amacında bile uygulama çağrısı seçiliyor",
        "Astrova uygulaması" in _cumle2,
        _cumle2,
    )

# Her uygulama hedefinin bir çağrı cümlesi olmalı: cümlesi olmayan hedef
# sessizce jenerik "gunluk" çağrısına düşer ve uygulama hiç anlatılmaz.
from sosyal.cagri import SITE_CAGRILARI, cagri_sec  # noqa: E402

for _anahtar in ("uygulama_gunluk", "uygulama_oda"):
    kontrol(f"{_anahtar} için çağrı tanımlı", _anahtar in SITE_CAGRILARI)

_c, _cumle = cagri_sec(ERISIM, _h, "tek_burc", 0)
kontrol("Uygulama çağrısı uygulamanın adını geçiriyor", "Astrova uygulaması" in _cumle, _cumle)
kontrol("Uygulama çağrısı alan adı söylemiyor", "astro-va.com" not in _cumle, _cumle)


# ── Sonuç ───────────────────────────────────────────────────

print(f"\n{gecen} geçti, {len(kalan)} kaldı")
for sorun in kalan:
    print(f"  KALDI: {sorun}")
raise SystemExit(1 if kalan else 0)
