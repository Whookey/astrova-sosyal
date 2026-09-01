"""Yorumlardan konu fırsatı çıkarma.

Hesabın altındaki yorumlar, ne anlatılması gerektiğini söyleyen tek ücretsiz
kaynak: insanlar zaten soruyorlar. Önceki hâlde bu veriye hiç bakılmıyordu ve
konu seçimi tamamen sitenin gün döngüsünden geliyordu.

**Nasıl okunuyor:** yalnızca resmi Instagram ucundan, kendi gönderilerimizin
yorumlarından (`GET /{media-id}/comments`). Kazıma yok, tarayıcı otomasyonu
yok, üçüncü taraf hesap yok. İzin (`instagram_business_manage_comments`)
yoksa modül sessizce boş dönüyor — öğrenme kapalı kalıyor, üretim devam
ediyor.

**Ne saklanıyor:** yalnızca sayılar. Yorumun metni, kim yazdığı, kimliği
hiçbir yere yazılmıyor (§22). Saklanan şey "son otuz günde ilişki konulu
soru kaç kez geldi" ve "hangi burç kaç kez anıldı" — bir sonraki videonun
konusunu seçmek için gereken tek şey bu.

**Ne yapılmıyor:** yoruma cevap yazılmıyor, yorum silinmiyor, gizlenmiyor.
Sistem okuyor, konuşmuyor.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from .ayar import Ayarlar
from .instagram import OlcumYok, yorumlari_al
from .metin import kucult

# Yorum toplama penceresi: bundan eski gönderilerin yorumları artık bugünün
# konusunu belirlemiyor.
PENCERE_GUN = 30

# Bir temanın plana etki edebilmesi için gereken soru sayısı. Tek bir yorum
# bir eğilim değil; üçü, aynı sorunun tekrar ettiği anlamına geliyor.
ETKI_ESIGI = 3

# Tema → o temayı işleyen formatlar.
TEMA_FORMATLARI = {
    "iliski": ("burc_uyumu", "iliski_dinamigi", "element_karsilastirma"),
    "yukselen": ("yukselen", "mini_test"),
    "natal": ("dogum_haritasi", "mit_vs_gercek"),
    "gunluk": ("gunun_burclari", "tek_burc"),
}

# Yorumda geçen ve temayı ele veren kelimeler. Küçük ve elle yazılmış olması
# bilinçli: bir sınıflandırıcı eğitmek, günde otuz yorum için kurulacak en
# pahalı çözüm olurdu.
TEMA_IZLERI = {
    "iliski": ("uyum", "sevgili", "ilişki", "iliski", "aşk", "ask", "eşim", "esim",
               "partner", "birlikte", "yürür mü", "yurur mu", "ayrıl"),
    "yukselen": ("yükselen", "yukselen", "doğum saat", "dogum saat", "saatim"),
    "natal": ("harita", "ay burc", "venüs", "venus", "merkür", "merkur", "ev "),
    "gunluk": ("bugün", "bugun", "yorum", "burcum ne"),
}

BURCLAR = {
    "aries": ("koç", "koc"),
    "taurus": ("boğa", "boga"),
    "gemini": ("ikizler",),
    "cancer": ("yengeç", "yengec"),
    "leo": ("aslan",),
    "virgo": ("başak", "basak"),
    "libra": ("terazi",),
    "scorpio": ("akrep",),
    "sagittarius": ("yay",),
    "capricorn": ("oğlak", "oglak"),
    "aquarius": ("kova",),
    "pisces": ("balık", "balik"),
}


def _temalar(metin: str) -> list[str]:
    kucuk = kucult(metin)
    return [tema for tema, izler in TEMA_IZLERI.items() if any(iz in kucuk for iz in izler)]


def _burclar(metin: str) -> list[str]:
    kucuk = kucult(metin)
    bulunan = []
    for anahtar, adlar in BURCLAR.items():
        if any(ad in kucuk for ad in adlar):
            bulunan.append(anahtar)
    return bulunan


def firsatlari_topla(ayarlar: Ayarlar, gecmis: list[dict], yol: Path) -> dict:
    """Son gönderilerin yorumlarını okur, tema ve burç sayılarını çıkarır.

    Dönen sözlük `reels/firsatlar.json` dosyasına da yazılıyor:

        {"guncelleme": "2026-09-01", "yorum": 42,
         "temalar": {"iliski": 12, "yukselen": 4},
         "burclar": {"scorpio": 7, "leo": 5},
         "ikililer": {"leo-scorpio": 3}}

    İzin yoksa `{"izin_yok": True}` dönüyor ve dosyaya dokunulmuyor: var olan
    fırsat listesini, ölçüm alınamadı diye silmek yanlış olurdu.
    """
    sinir = (date.today() - timedelta(days=PENCERE_GUN)).isoformat()
    temalar: dict[str, int] = {}
    burclar: dict[str, int] = {}
    ikililer: dict[str, int] = {}
    toplam = 0

    for kayit in gecmis:
        medya = str(kayit.get("gonderi_id") or "")
        if not medya or kayit.get("tarih", "") < sinir:
            continue
        try:
            yorumlar = yorumlari_al(medya, ayarlar)
        except OlcumYok as hata:
            metin = str(hata).lower()
            if "permission" in metin or "scope" in metin or "izin" in metin:
                return {"izin_yok": True, "sebep": str(hata)[:160]}
            continue

        for yorum in yorumlar:
            govde = str(yorum.get("text") or "")
            if not govde.strip():
                continue
            toplam += 1
            for tema in _temalar(govde):
                temalar[tema] = temalar.get(tema, 0) + 1
            bulunan = _burclar(govde)
            for burc in bulunan:
                burclar[burc] = burclar.get(burc, 0) + 1
            # İki burç birden anıldıysa bu bir uyum sorusu: en sık istenen
            # ikili, bir sonraki ilişki videosunun konusu olabilir.
            if len(bulunan) == 2:
                anahtar = "-".join(sorted(bulunan))
                ikililer[anahtar] = ikililer.get(anahtar, 0) + 1

    ozet = {
        "guncelleme": date.today().isoformat(),
        "yorum": toplam,
        "temalar": dict(sorted(temalar.items(), key=lambda x: -x[1])),
        "burclar": dict(sorted(burclar.items(), key=lambda x: -x[1])[:6]),
        "ikililer": dict(sorted(ikililer.items(), key=lambda x: -x[1])[:6]),
    }
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    return ozet


def firsatlari_oku(yol: Path) -> dict[str, int]:
    """Kayıtlı tema sayıları. Dosya yoksa boş — plan bundan etkilenmiyor."""
    if not yol.exists():
        return {}
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    temalar = veri.get("temalar")
    return temalar if isinstance(temalar, dict) else {}


def onerilen_formatlar(temalar: dict[str, int], adaylar: list[str]) -> tuple[list[str], str]:
    """Yorumlarda en çok sorulan temanın formatlarını öne alır.

    Eleme değil, daraltma: eşiği geçen bir tema varsa ve adaylar arasında o
    temayı işleyen format varsa yalnızca onlar kalıyor. Hiçbiri yoksa aday
    listesi olduğu gibi dönüyor — yorumlar bir öneri, bir emir değil.
    """
    if not temalar or not adaylar:
        return adaylar, ""
    tema, sayi = max(temalar.items(), key=lambda x: x[1])
    if sayi < ETKI_ESIGI:
        return adaylar, ""
    uygun = [a for a in adaylar if a in TEMA_FORMATLARI.get(tema, ())]
    if not uygun:
        return adaylar, ""
    return uygun, f"yorumlar: '{tema}' konusu son {PENCERE_GUN} günde {sayi} kez soruldu"
