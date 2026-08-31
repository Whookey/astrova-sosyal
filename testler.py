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

# ── Sonuç ───────────────────────────────────────────────────

print(f"\n{gecen} geçti, {len(kalan)} kaldı")
for sorun in kalan:
    print(f"  KALDI: {sorun}")
raise SystemExit(1 if kalan else 0)
