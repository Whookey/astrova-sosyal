"""Deney motoru: hangi varyantın deneneceğine karar veren yer.

Performans defteri "ne olmuş" diyor; burası "şimdi ne yapalım" diyor. İkisinin
ayrı olması gerekiyor, çünkü ölçmek ile karar vermek farklı hatalar yapıyor:
ölçüm eksik veriden yanlış sonuç çıkarıyor, karar ise doğru sonucu sonsuza
kadar tekrarlıyor.

Üç kural:

  1. **Denenmemiş varyant önce denenir.** Hiç ölçülmemiş bir kancanın skoru
     sıfır değil, bilinmiyor. Sıfır sayılırsa hiç seçilmez ve sonsuza kadar
     bilinmez kalır.
  2. **Az örnekle karar verilmez.** Üç videodan çıkan bir sonuç sonuç değil.
     Eşiğin altındaki varyantlar kazanan ilan edilmiyor, denenmeye devam
     ediyor.
  3. **Kazanan sonsuza kadar oynamaz.** Her üç seçimden biri kasıtlı olarak
     keşif: en az ölçülmüş varyant seçiliyor. Kazananın kazanmaya devam ettiği
     doğrulanmazsa, kazandığı gün doğru olan karar bir ay sonra yanlış olur.

Rastgelelik yok: seçim tohumdan (tarih + slot) türüyor. Aynı gün iki kez
çalıştırılan bir üretim aynı videoyu üretmeli, yoksa hangi varyantın
yayımlandığı kayıttan okunamaz hâle gelir.
"""
from __future__ import annotations

from dataclasses import dataclass

# Bir varyantın "ölçüldü" sayılması için gereken yayın sayısı.
EN_AZ_ORNEK = 3

# Kaç seçimden biri keşfe ayrılıyor. Üçte bir: günde üç video üreten bir
# sistemde günde yaklaşık bir keşif demek.
KESIF_PAYI = 3


@dataclass(frozen=True)
class Secim:
    """Seçilen varyant ve seçilme sebebi.

    Sebep bir dize ve `log.jsonl`e yazılıyor. Açıklanamayan bir kural, bir
    süre sonra kimsenin dokunmaya cesaret edemediği bir kurala dönüşüyor;
    "kacirma son 7 örnekte 0.42 aldı" cümlesi tartışılabilir bir karar.
    """

    deger: str
    sebep: str
    kesif: bool = False


def _ozetten(ozet: list[dict]) -> dict[str, dict]:
    return {satir["deger"]: satir for satir in ozet}


def sec(
    adaylar: list[str],
    ozet: list[dict],
    tohum: int,
    *,
    boyut: str = "",
    en_az_ornek: int = EN_AZ_ORNEK,
    kesif_payi: int = KESIF_PAYI,
) -> Secim:
    """Adaylardan birini seçer ve neden seçtiğini söyler.

    `ozet` `performans.PerformansDefteri.ozet()` çıktısı: her satırda `deger`,
    `ornek`, `platform`, `is`, `yeterli` alanları var.
    """
    if not adaylar:
        return Secim("", "aday yok")

    bilgi = _ozetten(ozet)
    denenmemis = [a for a in adaylar if a not in bilgi]

    if denenmemis:
        deger = denenmemis[tohum % len(denenmemis)]
        return Secim(deger, f"keşif: '{deger}' hiç denenmemiş", kesif=True)

    olculenler = [a for a in adaylar if bilgi[a].get("yeterli")]

    # Her üç seçimden biri keşif — en az ölçülmüş adayla.
    if tohum % kesif_payi == 0 or not olculenler:
        en_az = min(adaylar, key=lambda a: (bilgi[a]["ornek"], a))
        sebep = (
            f"keşif: '{en_az}' en az ölçülen ({bilgi[en_az]['ornek']} örnek)"
            if olculenler
            else f"keşif: hiçbir aday {en_az_ornek} örneğe ulaşmadı"
        )
        return Secim(en_az, sebep, kesif=True)

    def anahtar(ad: str):
        satir = bilgi[ad]
        return (satir["is"] if satir["is"] is not None else -1, satir["platform"])

    sirali = sorted(olculenler, key=anahtar, reverse=True)
    kazanan = sirali[0]
    satir = bilgi[kazanan]
    olcu = "iş" if satir["is"] is not None else "platform"
    puan = satir["is"] if satir["is"] is not None else satir["platform"]
    sebep = f"kazanan: '{kazanan}' {satir['ornek']} örnekte {olcu} skoru {puan}"
    if len(sirali) > 1:
        ikinci = bilgi[sirali[1]]
        ikinci_puan = ikinci["is"] if ikinci["is"] is not None else ikinci["platform"]
        sebep += f" (2. sıra '{sirali[1]}' {ikinci_puan})"
    if boyut:
        sebep = f"{boyut} · {sebep}"
    return Secim(kazanan, sebep)


def amac_dengesi(son_amaclar: list[str], obekler: dict[str, tuple[str, ...]]) -> list[str]:
    """Günün üç videosunun hangi öbeklerden geleceğini sıralar.

    §7: üçünü aynı amaçla üretme; keşif, topluluk ve ürün dengesini kur. Ama
    bunu sabit bir tabloya değil, son yayımlananlara bakarak yap — üç gün üst
    üste ürün videosu çıkmışsa dördüncü gün keşif öne alınıyor.

    Dönen liste öbek adları, slot sırasına göre.
    """
    sayac = {ad: 0 for ad in obekler}
    for amac in son_amaclar:
        for ad, amaclar in obekler.items():
            if amac in amaclar:
                sayac[ad] += 1

    # En az kullanılan öbek başa. Eşitlikte sabit sıra: keşif → topluluk →
    # ürün. Bir günün üç videosu üç ayrı öbekten gelsin diye liste tam
    # sıralanıyor, ilk üçü alınıyor.
    varsayilan = list(obekler)
    return sorted(varsayilan, key=lambda ad: (sayac[ad], varsayilan.index(ad)))
