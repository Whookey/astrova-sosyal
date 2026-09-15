"""Günün planı: hangi slotta hangi format, hangi amaçla, hangi varyantla.

Önceki hâlde plan diye bir şey yoktu; sıra vardı. Site bir format söylüyordu,
sistem onu 0, 1 ve 3 kaydırarak günün üç videosunu buluyordu. Bu, üç videonun
farklı **format** olmasını sağlıyordu ama farklı **amaç** taşımasını
sağlamıyordu: üçü de aynı sebeple, aynı uzunlukta, aynı çağrıyla çıkabiliyordu.

Planlayıcının çözdüğü asıl sorun ise başka: günün üç videosu birbirini
görmeyen üç ayrı süreçte üretiliyor. Windows Görev Zamanlayıcı 10:00, 15:30 ve
21:00'de üç ayrı `calistir.py` başlatıyor; hiçbiri diğerinin ne ürettiğini
bilmiyor. Plan bu yüzden bir kez hesaplanıp `reels/<tarih>/plan.json` dosyasına
yazılıyor: üç süreç de aynı dosyayı okuyor ve aynı günün üç videosu birbirinin
kopyası olmuyor.

Plan üç şeye bakıyor:

  · **Denge** (§7) — üç video üç ayrı amaç öbeğinden: keşif, topluluk, ürün.
    Öbek sırası sabit değil, son yayımlananlara bakıyor.
  · **Performans** (§15) — öbeğin içinden format ve varyant seçimi deney
    motoruna soruluyor; kararın sebebi plana yazılıyor.
  · **Tekrar** (§17) — son günlerde işlenmiş konu ve son üç haftada
    kullanılmış kanca eleniyor.

Plan bir kez yazıldıktan sonra o gün değişmiyor. Sebebi ölçüm: gün içinde
performans verisi değişirse plan da değişirdi ve akşamki video, sabah
kararlaştırılandan başka bir varyantla çıkardı — hangi varyantın yayımlandığı
kayıttan okunamaz hâle gelirdi.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .deney import amac_dengesi, sec
from .hafiza import Hafiza
from .icerik import (
    FORMAT_AMACLARI,
    ROTASYON,
    URETICILER,
    Baglam,
    gun_sayisi,
    gunun_gonderisi,
)
from .kanca import BANKA, KATEGORILER
from .kimlik import OBEKLER
from .performans import PerformansDefteri
from .yorumlar import onerilen_formatlar

# Bir formatın yeniden kullanılabilmesi için geçmesi gereken gün. Konu
# penceresinden (hafiza.PENCERE_GUN) kısa: aynı format farklı burçla farklı bir
# video, aynı konu değil.
FORMAT_PENCERESI = 2

UZUNLUKLAR = ("kisa", "orta", "uzun")
ACIKLAMA_VARYANTLARI = ("baglam", "merak", "fayda")

@dataclass
class PlanSatiri:
    """Bir slotun kararı ve o kararın sebepleri."""

    slot: int
    format: str
    amac: str
    obek: str
    uzunluk: str
    aciklama_varyanti: str
    kanca_kategori: str
    cagri_turu: str
    yedekler: list[str] = field(default_factory=list)
    sebepler: list[str] = field(default_factory=list)

    def baglam(self, tarih: str, hafiza: Hafiza) -> Baglam:
        """Bu satırdan bir üretim bağlamı kurar."""
        return Baglam(
            tarih=tarih,
            slot=self.slot,
            amac=self.amac,
            tohum=gun_sayisi(tarih) + self.slot,
            uzunluk=self.uzunluk,
            aciklama_varyanti=self.aciklama_varyanti,
            tercih_kanca_kategori=self.kanca_kategori,
            tercih_cagri_turu=self.cagri_turu,
            kullanilmis_kanca=hafiza.kullanilmis("hook_variant", tarih),
            kullanilmis_cagri=hafiza.kullanilmis("cta_variant", tarih),
        )


def plan_yolu(kok: Path, tarih: str) -> Path:
    return kok / tarih / "plan.json"


def _kurulabilir_mi(veri: dict, format_: str, tarih: str) -> str:
    """Format bugünkü veriyle kurulabiliyor mu; kurulabiliyorsa konusu.

    Bazı formatlar veriye bağlı: `mini_test` sitenin karakter özetini üç
    maddeye bölemezse kurulmuyor, `iliski_dinamigi` analiz bölümü yoksa.
    Kurulamayan bir formatı plana yazmak, o slotu üretim anında düşürmek
    demek olurdu — burada denenip eleniyor, hiçbir şey yayımlanmadan.
    """
    try:
        gonderi = gunun_gonderisi(
            veri, format_, ctx=Baglam(tarih=tarih, tohum=gun_sayisi(tarih))
        )
    except Exception:  # noqa: BLE001 — hangi sebeple olursa olsun kurulamıyor
        return ""
    return gonderi.konu or format_


def _kanca_kategorileri(format_: str) -> list[str]:
    """Bu formatın bankasında gerçekten bulunan kanca kategorileri."""
    kategoriler = {k.kategori for k in BANKA.get(format_, ())}
    return [k for k in KATEGORILER if k in kategoriler]


def gunun_plani(
    kok: Path,
    tarih: str,
    veri: dict,
    hafiza: Hafiza,
    defter: PerformansDefteri,
    yenile: bool = False,
    firsatlar: dict[str, int] | None = None,
) -> list[PlanSatiri]:
    """Günün üç slotunu planlar; varsa diskteki planı okur.

    Planın diske yazılması, günün üç bağımsız çalıştırmasının aynı kararı
    görmesini sağlıyor. `yenile` yalnızca elle yeniden planlamak için.

    **Yalnızca bugünün planı diske yazılıyor.** `--gun` ile başka bir tarih
    (geçmiş ya da gelecek) denendiğinde bu fonksiyon hâlâ bir plan döndürüyor
    ama onu kalıcı yapmıyor. Sebebi yaşanmış bir hata: 2026-09-01'de birkaç
    gelecek tarih elle denenmiş (`--gun 2026-09-04` vb.) ve o anki (henüz
    hiçbir ölçüm birikmemiş) performans defteriyle hesaplanan planlar
    `reels/<tarih>/plan.json` dosyalarına yazılmış. O dosyalar "bugünün
    planı" sanıldığı için günler sonra gerçekten geldiklerinde sistem onları
    olduğu gibi okudu — beş gün boyunca her slot "hiç denenmemiş" diye
    keşif moduna düştü, çünkü plan hâlâ 1 Eylül'deki boş deftere bakıyordu.
    Üretilmiş videoların biriktirdiği gerçek ölçüm hiç devreye giremedi.
    Bugün dışındaki bir tarih için plan yalnızca önizleme: her çağrıda
    tazeden hesaplanıyor ve sonraki gerçek gün onu hiç görmüyor.
    """
    bugun = date.today().isoformat()
    yol = plan_yolu(kok, tarih)
    if yol.exists() and not yenile:
        try:
            ham = json.loads(yol.read_text(encoding="utf-8"))
            return [PlanSatiri(**satir) for satir in ham]
        except (json.JSONDecodeError, OSError, TypeError):
            # Bozuk plan yüzünden gün boşa gitmesin: yeniden planlanıyor.
            pass

    tohum = gun_sayisi(tarih)
    obek_sirasi = amac_dengesi(hafiza.son_amaclar(tarih), OBEKLER)

    # Son iki günde kullanılmış formatlar ve son günlerde işlenmiş konular.
    son_formatlar = {
        k.get("format", "")
        for k in hafiza.kayitlar
        if k.get("tarih", "") and k.get("tarih", "") >= _geri(tarih, FORMAT_PENCERESI)
    }

    satirlar: list[PlanSatiri] = []
    kullanilan: set[str] = set()

    for slot, obek in enumerate(obek_sirasi[:3], start=1):
        amaclar = OBEKLER[obek]
        adaylar: list[str] = []
        yedekler: list[str] = []

        for format_, format_amaclari in FORMAT_AMACLARI.items():
            if format_ in kullanilan or format_ not in URETICILER:
                continue
            # Ölçümle emekli edilmiş formatlar plana hiç girmiyor
            # (gerekçe ve sayılar: icerik.ROTASYON). Elle üretim
            # (`--format mit_vs_gercek`) bu süzgeci hiç görmüyor.
            if format_ not in ROTASYON:
                continue
            if not set(format_amaclari) & set(amaclar):
                continue
            konu = _kurulabilir_mi(veri, format_, tarih)
            if not konu:
                continue
            if hafiza.konu_islendi_mi(tarih, konu):
                continue
            (yedekler if format_ in son_formatlar else adaylar).append(format_)

        # Son iki günde kullanılmış formatlar yalnızca başka aday yoksa
        # kullanılıyor: format tekrarı konudan daha az rahatsız edici ama
        # yine de tekrar.
        havuz = adaylar or yedekler
        if not havuz:
            # Öbek doldurulamadı: kalan bütün formatlar deneniyor. Bir slotun
            # boş kalması, biraz dengesiz bir günden kötü.
            # Son çare de rotasyonun içinden: bir slotu doldurmak için
            # emekli bir formata dönmek, o slotu 200 izlenmeye razı olmak
            # demek. Rotasyondaki altı format bir günde tükenmiyor.
            havuz = [
                f for f in ROTASYON
                if f in URETICILER
                and f not in kullanilan
                and _kurulabilir_mi(veri, f, tarih)
            ]
        if not havuz:
            continue

        sebepler: list[str] = []
        # Yorumlarda tekrar eden soru varsa aday listesi ona daralıyor (§18).
        havuz, yorum_sebebi = onerilen_formatlar(firsatlar or {}, havuz)
        if yorum_sebebi:
            sebepler.append(yorum_sebebi)
        format_secimi = sec(havuz, defter.ozet("format"), tohum + slot, boyut="format")
        sebepler.append(format_secimi.sebep)
        format_ = format_secimi.deger

        # Amaç: formatın taşıyabildiği amaçlar ile öbeğin kesişimi.
        format_amaclari = FORMAT_AMACLARI.get(format_, amaclar)
        ortak = [a for a in format_amaclari if a in amaclar] or list(format_amaclari)
        amac = ortak[0]

        kategoriler = _kanca_kategorileri(format_)
        kanca_secimi = sec(
            kategoriler, defter.ozet("hook_category", amac), tohum + slot * 3,
            boyut="kanca",
        )
        sebepler.append(kanca_secimi.sebep)

        uzunluk_secimi = sec(
            list(UZUNLUKLAR), defter.ozet("length_bucket", amac), tohum + slot * 5,
            boyut="uzunluk",
        )
        sebepler.append(uzunluk_secimi.sebep)

        aciklama_secimi = sec(
            list(ACIKLAMA_VARYANTLARI), defter.ozet("caption_variant", amac),
            tohum + slot * 7, boyut="aciklama",
        )
        sebepler.append(aciklama_secimi.sebep)

        satirlar.append(
            PlanSatiri(
                slot=slot,
                format=format_,
                amac=amac,
                obek=obek,
                uzunluk=uzunluk_secimi.deger or "orta",
                aciklama_varyanti=aciklama_secimi.deger or "baglam",
                kanca_kategori=kanca_secimi.deger,
                # Çağrı türü amaçtan geliyor (`cagri.AMAC_TURU`); deney motoru
                # burada devreye girmiyor çünkü tür ile amaç aynı şeyi
                # söylüyor ve ikisini ayrı ayrı denemek, amacı ölçülemez yapar.
                cagri_turu="",
                yedekler=[f for f in havuz if f != format_][:3],
                sebepler=sebepler,
            )
        )
        kullanilan.add(format_)

    # Yalnızca bugünün planı kalıcı: bir önizleme ya da test çağrısı
    # (`--gun 2026-09-20` gibi) gerçek günü önceden kilitlememeli.
    if tarih == bugun:
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(
            json.dumps([asdict(s) for s in satirlar], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return satirlar


def _geri(tarih: str, gun: int) -> str:
    """Tarihten `gun` kadar geri. Bozuk tarihte boş dize: karşılaştırma
    yapılamıyorsa hiçbir format elenmiyor."""
    try:
        return (date.fromisoformat(tarih) - timedelta(days=gun)).isoformat()
    except ValueError:
        return ""


def slot_satiri(plan: list[PlanSatiri], slot: int) -> PlanSatiri | None:
    for satir in plan:
        if satir.slot == slot:
            return satir
    return None
