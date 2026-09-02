"""Performans defteri: yayımlanan videonun ne getirdiği.

Bu dosyaya kadar sistem tek yönlüydü — üretiyor, yayımlıyor, unutuyor. Ertesi
gün yine üretiyordu ve dünkü videonun izlenip izlenmediğini bilmiyordu. Bir
otomasyonun en pahalı hâli bu: her gün aynı hatayı aynı güvenle tekrarlıyor.

Burada iki ayrı ölçü kümesi var ve **karıştırılmamaları** gerekiyor (§16):

  · **Platform ölçüleri** — izlenme, erişim, kaydetme, paylaşma, yorum,
    ortalama izlenme süresi. Instagram'ın resmi ölçüm ucundan geliyor
    (`GET /{media-id}/insights`).
  · **İş ölçüleri** — siteye gelen ziyaret, hesaplama, satın alma. Instagram
    bunları bilmiyor ve bilemez. Sitede GA4 kurulu ve `utm_content` alanında
    her videonun kimliği duruyor; oradan dışa aktarılan bir özet
    `reels/site-olculeri.json` dosyasına konursa buradaki özet onu da
    okuyor. Konmazsa sistem yalnızca platform tarafından öğreniyor ve bunu
    açıkça söylüyor — olmayan bir veriyi varmış gibi kullanmak, yanlış
    kararı emin bir sesle vermek olurdu.

Yüksek izlenme + düşük tıklama bir başarısızlık değil, farklı bir başarı:
erişim videosu erişim getiriyor. Bu yüzden karşılaştırma her zaman **aynı
amaçtaki** videolar arasında yapılıyor.
"""
from __future__ import annotations

import csv
import json
import re
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

from .ayar import Ayarlar
from .instagram import OlcumYok, medya_olculeri

# Ölçüm penceresi: bir Reel'in izlenmesi ilk günlerde birikiyor ama kuyruğu
# uzun. Otuz gün, "artık değişmez" demek için makul; daha eskisini her gün
# yeniden sormak kotayı boşa harcıyor.
OLCUM_PENCERESI = 30

# Bir ölçümün tazeliği. Aynı gün ikinci kez çalıştırıldığında API'ye
# gidilmiyor: ölçüler saatlik değişse de karar saatlik değişmiyor.
TAZE_SAAT = 18


def _sayi(deger) -> float:
    try:
        return float(deger)
    except (TypeError, ValueError):
        return 0.0


# Süresi hiçbir yerden bulunamayan bir video için tutulma teriminin bölenini
# neye koyacağımız. Ölçülen videoların uzunluğu 20–37 saniye arasında ve
# ortası buraya denk geliyor. Uydurma bir bölen, evet — ama alternatifi
# terimi sıfır bırakmak ve o **bilerek yanlış** bir cevap: tutulma terimi
# skorun ağır kısmı, sıfır kalan video ne yaparsa yapsın sona düşüyor.
# Yaklaşık bir cevap, kesin bir yanlıştan iyi; kesin cevap ise zaten
# `_sure_bul` ile aranıyor ve genellikle bulunuyor.
VARSAYILAN_SURE = 26.0


def _sure_bul(kok: Path, tarih: str, medya: str) -> float:
    """Yayımlanmış videonun süresini üretim klasöründen okur.

    Süre normalde `kimlik.duration_s` alanında duruyor; ama kimlik katmanı
    sonradan eklendi ve ondan önce yayımlanmış videoların kaydında yok.
    Süresi olmayan kayıt tutulma terimini alamıyor, o terim de skorun ağırlıklı
    kısmı — yani ölçüm, en çok izlenen videoyu sıralamanın ortasına
    düşürebiliyordu.

    Üretim klasöründeki `metadata.json` hem `gonderi_id` hem `sure_sn`
    taşıyor; ikisi eşleştirilerek süre geri kazanılıyor. Klasör silinmişse
    sıfır dönüyor ve çağıran taraf varsayılana düşüyor.
    """
    if not tarih or not medya:
        return 0.0
    for meta in sorted((kok / tarih).glob("reel-*/metadata.json")):
        try:
            veri = json.loads(meta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if str(veri.get("gonderi_id") or "") == medya:
            return _sayi(veri.get("sure_sn"))
    return 0.0


# ── GA4 dışa aktarımı ───────────────────────────────────────
#
# Instagram siteye ne olduğunu bilmiyor; GA4 biliyor ama okunması için servis
# hesabı, ek bir paket ve ikinci bir gizli anahtar isteyen bir API'si var.
# Günde üç video üreten bir sistem için bu üçü de fazla: GA4 ekranından
# indirilen CSV aynı veriyi taşıyor ve indirmek tek tık.
#
# Beklenen tablo: bir sütunda içerik kimliği (`utm_content` boyutu), diğer
# sütunlarda sayılar. Sütun adları aranmıyor, **değerlerden** bulunuyor:
# GA4'ün arayüz dili Türkçe de olabilir İngilizce de, ve rapor türüne göre
# başlık "Manuel reklam içeriği" de olabilir "Manual ad content" da.

_KIMLIK_BICIMI = re.compile(r"^ig_\d{8}_s\d{2}$")

# Başlıktan tanınan sütunlar. Sıra önemli: bir başlık birden çok kalıba
# uyabiliyor ("Engaged sessions" hem oturum hem etkileşim) ve ilk eşleşen
# kazanıyor. Tanınmayan sütunlar atılmıyor, kendi adlarıyla saklanıyor —
# skorlama onları kullanmıyor ama insan raporda görebiliyor.
_SUTUN_ESLESMESI = (
    ("satis", ("purchase", "satın alma", "satin alma", "satış", "satis", "transaction", "sipariş")),
    ("hesaplama", ("calculator", "hesaplama", "chart_viewed", "harita", "completed")),
    ("oturum", ("session", "oturum")),
    ("kullanici", ("user", "kullanıcı", "kullanici")),
)


def _sayiya_cevir(ham: str) -> float | None:
    """Hücreyi sayıya çevirir; sayı değilse None.

    GA4 dışa aktarımı bölgeye göre binlik ayıracı kullanıyor ("1.234" ya da
    "1,234") ve ikisi birbirinin ondalık ayıracı. Üç haneli gruplar binlik
    sayılıyor, kalan tek ayıraç ondalık.
    """
    # Bölünmez boşluk GA4 çıktısında binlik ayıracı olarak geçiyor ve gözle
    # normal boşluktan ayırt edilemiyor; ikisi de siliniyor.
    temiz = (ham or "").strip().replace(" ", "").replace("\u00a0", "")
    if not temiz:
        return None
    if re.fullmatch(r"-?\d{1,3}([.,]\d{3})+", temiz):
        temiz = re.sub(r"[.,]", "", temiz)
    else:
        temiz = temiz.replace(",", ".")
    try:
        return float(temiz)
    except ValueError:
        return None


def _sutun_adi(baslik: str, alinmis: set[str]) -> str:
    kucuk = baslik.strip().lower()
    for ad, izler in _SUTUN_ESLESMESI:
        if ad in alinmis:
            continue
        if any(iz in kucuk for iz in izler):
            return ad
    # Tanınmayan sütun kendi adıyla kalıyor: sadeleştirilmiş, boşluksuz.
    return re.sub(r"[^a-z0-9]+", "_", kucuk).strip("_") or "sutun"


def ga4_csv_oku(yol: Path) -> tuple[dict[str, dict], list[str]]:
    """GA4 CSV dışa aktarımını `{content_id: {ölçü: sayı}}` hâline getirir.

    Dönen ikinci değer, tanınan sütunların adları — çağıran taraf bunu ekrana
    yazıyor: yanlış sütunun "satış" sanılması, sessizce yanlış karar vermek
    demek olurdu.
    """
    ham = yol.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    # GA4 dosyanın başına ve sonuna `#` ile başlayan bilgi satırları koyuyor.
    satirlar = [s for s in ham if s.strip() and not s.lstrip().startswith("#")]
    if not satirlar:
        return {}, []

    ayirac = ";" if satirlar[0].count(";") > satirlar[0].count(",") else ","
    tablo = list(csv.reader(satirlar, delimiter=ayirac))

    # Kimlik sütunu: değerleri `ig_YYYYMMDD_sNN` kalıbına uyan sütun.
    sayaclar: dict[int, int] = {}
    for satir in tablo:
        for i, hucre in enumerate(satir):
            if _KIMLIK_BICIMI.match(hucre.strip()):
                sayaclar[i] = sayaclar.get(i, 0) + 1
    if not sayaclar:
        return {}, []
    kimlik_sutunu = max(sayaclar, key=lambda i: sayaclar[i])

    # Başlık: ilk veri satırından önceki son satır.
    ilk_veri = next(
        i for i, satir in enumerate(tablo)
        if len(satir) > kimlik_sutunu and _KIMLIK_BICIMI.match(satir[kimlik_sutunu].strip())
    )
    basliklar = tablo[ilk_veri - 1] if ilk_veri else []

    adlar: dict[int, str] = {}
    alinmis: set[str] = set()
    for i in range(max(len(b) for b in tablo)):
        if i == kimlik_sutunu:
            continue
        baslik = basliklar[i] if i < len(basliklar) else f"sutun_{i}"
        ad = _sutun_adi(baslik, alinmis)
        adlar[i] = ad
        alinmis.add(ad)

    cikti: dict[str, dict] = {}
    for satir in tablo[ilk_veri:]:
        if len(satir) <= kimlik_sutunu:
            continue
        kimlik = satir[kimlik_sutunu].strip()
        if not _KIMLIK_BICIMI.match(kimlik):
            continue
        olculer: dict[str, float] = {}
        for i, ad in adlar.items():
            if i >= len(satir):
                continue
            sayi = _sayiya_cevir(satir[i])
            if sayi is not None:
                olculer[ad] = sayi
        if olculer:
            cikti[kimlik] = olculer

    taninanlar = [ad for ad in adlar.values() if ad in {a for a, _ in _SUTUN_ESLESMESI}]
    return cikti, taninanlar


def site_olculerini_birlestir(kaynak: Path, hedef: Path) -> tuple[int, list[str]]:
    """Dışa aktarımı `reels/site-olculeri.json` dosyasıyla birleştirir.

    Var olan kayıtlar korunuyor: her dışa aktarım bir tarih aralığını
    kapsıyor ve ikincisi birincisini silerse eski videoların iş verisi
    kaybolur.
    """
    if kaynak.suffix.lower() == ".json":
        yeni = json.loads(kaynak.read_text(encoding="utf-8-sig"))
        taninanlar = []
        if not isinstance(yeni, dict):
            return 0, []
    else:
        yeni, taninanlar = ga4_csv_oku(kaynak)

    mevcut: dict = {}
    if hedef.exists():
        try:
            okunan = json.loads(hedef.read_text(encoding="utf-8"))
            if isinstance(okunan, dict):
                mevcut = okunan
        except (json.JSONDecodeError, OSError):
            mevcut = {}

    for kimlik, olculer in yeni.items():
        if isinstance(olculer, dict):
            mevcut.setdefault(kimlik, {}).update(olculer)

    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(json.dumps(mevcut, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(yeni), taninanlar


def satislari_cek(site: str, gizli_anahtar: str, hedef: Path) -> tuple[int, int]:
    """Sitedeki sipariş tablosundan içerik kimliği başına satışı alır.

    Neden GA4'ten değil de doğrudan siteden: ödeme Shopier'in alan adında
    yapılıyor ve alıcı siteye oradan dönüyor. GA4 için bu, yönlendireni
    `shopier.com` olan yeni bir oturum — satın alma, onu getiren videoyla aynı
    oturumda olmadığı için kampanyaya hiç yazılmıyor. Yani `is_skoru`nun en ağır
    terimi (`satis * 20`) GA4 dışa aktarımından hiçbir zaman gelmiyor.

    Site tarafında kimlik siparişin kendi satırında duruyor, o yüzden bu kopuş
    orada önemsiz. Burada yapılan tek şey o sayıyı alıp GA4'ten gelen oturum ve
    hesaplama sayılarının yanına yazmak.

    Dönen ikili: (kaç videoya satış yazıldı, toplam satış).

    Var olan alanlar korunuyor — `oturum` ve `hesaplama` GA4'ten geliyor ve
    onları silmek, iki kaynaktan birini her seferinde diğerine ezdirmek olurdu.
    """
    if not site or not gizli_anahtar:
        raise ValueError("ASTROVA_SITE ve ASTROVA_CRON_GIZLI gerekli.")

    istek = urllib.request.Request(
        f"{site.rstrip('/')}/api/social/atif",
        headers={"x-cron-secret": gizli_anahtar, "accept": "application/json"},
    )
    with urllib.request.urlopen(istek, timeout=30) as cevap:
        govde = json.loads(cevap.read().decode("utf-8"))

    if not govde.get("success"):
        hata = (govde.get("error") or {}).get("message", "bilinmeyen hata")
        raise RuntimeError(f"Site atıf ölçüsü vermedi: {hata}")

    veri = govde.get("data") or {}
    if not veri.get("hazir"):
        raise RuntimeError(veri.get("not") or "Site atıf ölçüsü henüz hazır değil.")

    olculer = veri.get("olculer") or {}
    if not isinstance(olculer, dict):
        return 0, 0

    mevcut: dict = {}
    if hedef.exists():
        try:
            okunan = json.loads(hedef.read_text(encoding="utf-8"))
            if isinstance(okunan, dict):
                mevcut = okunan
        except (json.JSONDecodeError, OSError):
            mevcut = {}

    toplam = 0
    for kimlik, sayilar in olculer.items():
        if not isinstance(sayilar, dict):
            continue
        satir = mevcut.setdefault(kimlik, {})
        satir.update(sayilar)
        toplam += int(_sayi(sayilar.get("satis")))

    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(json.dumps(mevcut, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(olculer), toplam


class PerformansDefteri:
    """`reels/performans.json` — içerik kimliği başına tek satır."""

    def __init__(self, yol: Path) -> None:
        self.yol = yol
        self.kayitlar: dict[str, dict] = self._oku()

    def _oku(self) -> dict[str, dict]:
        if not self.yol.exists():
            return {}
        try:
            veri = json.loads(self.yol.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # Bozuk defter yüzünden üretim durmamalı: en kötü ihtimalle
            # öğrenme sıfırlanır ve sistem keşif moduna döner.
            return {}
        return veri if isinstance(veri, dict) else {}

    def yaz(self) -> None:
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        self.yol.write_text(
            json.dumps(self.kayitlar, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # ── Toplama ─────────────────────────────────────────────

    def _taze_mi(self, kayit: dict) -> bool:
        an = kayit.get("olcum_ani", "")
        try:
            olculdu = datetime.fromisoformat(an)
        except ValueError:
            return False
        return datetime.now() - olculdu < timedelta(hours=TAZE_SAAT)

    def guncelle(self, ayarlar: Ayarlar, gecmis: list[dict], zorla: bool = False) -> dict:
        """Yayımlanmış videoların ölçülerini Instagram'dan çeker.

        `gecmis` içerik hafızasının kayıtları (`hafiza.Hafiza.kayitlar`).
        Ölçüm penceresinin dışındakiler ve bugün zaten ölçülmüş olanlar
        atlanıyor.

        Dönen özet ekrana yazılıyor: kaç video ölçüldü, kaçı atlandı, izin
        sorunu var mı. Hata durumunda iş durmuyor — ölçüm alınamaması, ertesi
        günün üretimini engellemez.
        """
        sinir = (date.today() - timedelta(days=OLCUM_PENCERESI)).isoformat()
        ozet = {"olculen": 0, "atlanan": 0, "hata": 0, "izin_yok": False, "sebep": ""}

        for kayit in gecmis:
            medya = str(kayit.get("gonderi_id") or "")
            kimlik = kayit.get("kimlik") or {}
            icerik_id = kimlik.get("content_id") or ""
            if not medya or kayit.get("tarih", "") < sinir:
                continue
            if not icerik_id:
                # Kimliksiz eski kayıtlar: medya kimliği anahtar oluyor ki
                # ölçüm yine de bir yere yazılabilsin.
                icerik_id = f"ig_medya_{medya}"

            mevcut = self.kayitlar.get(icerik_id, {})
            if not zorla and self._taze_mi(mevcut):
                ozet["atlanan"] += 1
                continue

            try:
                olculer = medya_olculeri(medya, ayarlar)
            except OlcumYok as hata:
                ozet["hata"] += 1
                ozet["sebep"] = str(hata)[:160]
                metin = str(hata).lower()
                if "permission" in metin or "izin" in metin or "scope" in metin:
                    ozet["izin_yok"] = True
                    # İzin yoksa kalanları denemenin anlamı yok: hepsi aynı
                    # jetonla sorulacak ve hepsi aynı cevabı alacak.
                    break
                continue

            satir = dict(mevcut)
            satir.update(
                {
                    "content_id": icerik_id,
                    "media_id": medya,
                    "tarih": kayit.get("tarih", ""),
                    "format": kayit.get("format", ""),
                    "konu": kayit.get("konu", ""),
                    "kimlik": kimlik,
                    "olculer": olculer,
                    "olcum_ani": datetime.now().isoformat(timespec="seconds"),
                }
            )
            # Kimlikte süre yoksa üretim klasöründen aranıyor: tutulma terimi
            # onsuz hesaplanamıyor ve hesaplanamayan terim, kaydı sessizce
            # sıralamanın sonuna atıyor.
            if not _sayi(kimlik.get("duration_s")):
                sure = _sure_bul(self.yol.parent, kayit.get("tarih", ""), medya)
                if sure:
                    satir["sure_sn"] = sure
            self.kayitlar[icerik_id] = satir
            ozet["olculen"] += 1

        if ozet["olculen"]:
            self.yaz()
        return ozet

    def site_olculerini_al(self, yol: Path) -> int:
        """Site tarafından dışa aktarılmış ölçüleri defterle birleştirir.

        Beklenen biçim, GA4'ten `utm_content` kırılımıyla alınabilecek en sade
        hâl:

            {"ig_20260901_s02": {"oturum": 120, "hesaplama": 14, "satis": 1}}

        Alan adları sabit değil; ne varsa olduğu gibi saklanıyor ve `ozet`
        yalnızca bildiği adları kullanıyor. Dosya yoksa sessizce geçiliyor:
        bu veri isteğe bağlı ve olmaması bir hata değil.
        """
        if not yol.exists():
            return 0
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return 0
        if not isinstance(veri, dict):
            return 0

        eklendi = 0
        for icerik_id, olculer in veri.items():
            if not isinstance(olculer, dict):
                continue
            satir = self.kayitlar.setdefault(icerik_id, {"content_id": icerik_id})
            satir["site"] = olculer
            eklendi += 1
        if eklendi:
            self.yaz()
        return eklendi

    # ── Değerlendirme ───────────────────────────────────────

    @staticmethod
    def platform_skoru(kayit: dict) -> float:
        """Bir videonun platform başarısı — erişimine göre normalleştirilmiş.

        Ham izlenme sayısı karşılaştırma için işe yaramıyor: hesap büyüdükçe
        her video daha çok izleniyor ve iki ay önceki bir kanca, bugünkünden
        daha kötü görünüyor. Ölçülen şey, gösterilen kişilerin ne yaptığı.

        Ağırlıklar §16'nın sırasından geliyor: paylaşma ve kaydetme, beğeniden
        ağır — ikisi de videonun akışta yeniden gösterilmesini sağlayan
        sinyaller ve ikisi de istenmeden yapılmıyor.
        """
        olculer = kayit.get("olculer") or {}
        erisim = _sayi(olculer.get("reach")) or _sayi(olculer.get("views"))
        if erisim <= 0:
            return 0.0
        puan = (
            _sayi(olculer.get("shares")) * 5
            + _sayi(olculer.get("saved")) * 4
            + _sayi(olculer.get("comments")) * 3
            + _sayi(olculer.get("likes")) * 1
        ) / erisim
        # Ortalama izlenme süresi milisaniye geliyor; saniyeye çevrilip
        # videonun kendi süresine oranlanıyor. Süre önce kimlikten, sonra
        # ölçüm sırasında üretim klasöründen kurtarılan `sure_sn` alanından
        # okunuyor; ikisi de yoksa `VARSAYILAN_SURE` kullanılıyor. Terimi
        # sıfır bırakmak bir seçenek değil: bu terim skorun ağır kısmı ve
        # sıfır kalan kayıt, gerçekte ne yaparsa yapsın sonuncu oluyor.
        kimlik = kayit.get("kimlik") or {}
        sure = _sayi(kimlik.get("duration_s")) or _sayi(kayit.get("sure_sn"))
        izlenme = _sayi(olculer.get("ig_reels_avg_watch_time")) / 1000.0
        if izlenme > 0:
            puan += min(1.5, izlenme / (sure or VARSAYILAN_SURE)) * 0.6
        return round(puan, 4)

    @staticmethod
    def is_skoru(kayit: dict) -> float | None:
        """İş başarısı: siteye gelen ve bir şey yapan kişi.

        Site ölçüsü yoksa `None` dönüyor — sıfır değil. İkisi çok farklı
        şeyler: sıfır "kimse gelmedi", `None` "bilmiyoruz" demek ve bilinmeyen
        bir şeye göre karar vermek en pahalı hata türü.
        """
        site = kayit.get("site")
        if not isinstance(site, dict) or not site:
            return None
        oturum = _sayi(site.get("oturum") or site.get("sessions"))
        hesaplama = _sayi(site.get("hesaplama") or site.get("calculations"))
        satis = _sayi(site.get("satis") or site.get("purchases"))
        return round(satis * 20 + hesaplama * 3 + oturum * 1, 3)

    def ozet(self, boyut: str, amac: str = "", en_az_ornek: int = 3) -> list[dict]:
        """Bir varyant boyutunu değerlerine göre özetler.

        `boyut` kimlik sözlüğündeki anahtar: "hook_category", "format",
        "cta_variant", "caption_variant", "destination", "length_bucket",
        "intent", "visual_variant".

        `amac` verilirse yalnızca o amaçla üretilmiş videolar karşılaştırılıyor
        — erişim videosunu dönüşüm videosuyla yarıştırmak, ikisini de yanlış
        ölçmek olurdu.

        Sonuç, örnek sayısı `en_az_ornek`in altında olanlar dâhil dönüyor;
        eleme kararı çağırana ait, çünkü keşif için az örnekli varyantlar da
        gerekiyor.
        """
        gruplar: dict[str, list[dict]] = {}
        for kayit in self.kayitlar.values():
            kimlik = kayit.get("kimlik") or {}
            if amac and kimlik.get("intent") != amac:
                continue
            # Kimlik katmanından önce yayımlanmış videolarda varyant alanları
            # yok ama formatı kaydın kendisinde duruyor. Üst düzeye düşmek,
            # o videoları format karşılaştırmasına dâhil ediyor; amaç bazlı
            # karşılaştırmaya giremiyorlar çünkü amaçları bilinmiyor.
            deger = kimlik.get(boyut) or kayit.get(boyut)
            if not deger:
                continue
            gruplar.setdefault(str(deger), []).append(kayit)

        cikti: list[dict] = []
        for deger, kayitlar in gruplar.items():
            platform = [self.platform_skoru(k) for k in kayitlar]
            is_puanlari = [p for p in (self.is_skoru(k) for k in kayitlar) if p is not None]
            cikti.append(
                {
                    "deger": deger,
                    "ornek": len(kayitlar),
                    "platform": round(sum(platform) / len(platform), 4) if platform else 0.0,
                    "is": round(sum(is_puanlari) / len(is_puanlari), 3) if is_puanlari else None,
                    "yeterli": len(kayitlar) >= en_az_ornek,
                    "son": max((k.get("tarih", "") for k in kayitlar), default=""),
                }
            )
        # İş ölçüsü varsa o önce gelir (§16): iş metriği platform metriğinin
        # üstünde. Yoksa platform sırası kullanılıyor.
        cikti.sort(key=lambda x: (x["is"] if x["is"] is not None else -1, x["platform"]), reverse=True)
        return cikti
