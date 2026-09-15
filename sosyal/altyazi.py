"""Altyazı bölümleme: cümleyi anlam öbeklerine ayırmak.

Önceki hâl kelimeleri üçerli sayıyordu ve ekranda şunlar çıkıyordu:

    "Bugün bağlantı kurmak,"
    "tek başına düşünmekten"
    "daha verimli."

Üçü de yarım. İzleyici cümleyi kafasında birleştirmek zorunda kalıyor ve
saniyede bir değişen yazıyla bunu yapamıyor. Bir de ekranda tek başına kalan
kelimeler oluyor — "ve", "ama" — ki onlar hiçbir şey anlatmıyor.

Buradaki bölme üç şeye birden bakıyor:

  1. **Noktalama.** Nokta ve virgül, cümlenin yazarı tarafından konmuş
     duraklama işaretleri. En güçlü kesme yeri onlar.
  2. **Gerçek konuşma boşluğu.** Seslendirme kelime zamanlaması veriyor; iki
     kelime arasındaki sessizlik uzunsa konuşan kişi orada duruyor demektir
     ve bölmenin doğal yeri orası.
  3. **Uzunluk.** Bir öbek telefonda iki satırı geçmemeli ve tek bakışta
     okunmalı: hedef otuz dört harf, tavan kırk altı.

Bir öbek asla tek kelimeden oluşmuyor: kalan tek kelime bir öncekine
ekleniyor.

Zamanlama uydurulmuyor. Öbeğin ekrana gelme anı, içindeki ilk kelimenin
gerçekten söylendiği an; kalkma anı son kelimenin bittiği an. Bu yüzden yazı
sesin ne önünde ne arkasında.
"""
from __future__ import annotations

from dataclasses import dataclass

# Öbek uzunluğu sınırları (harf). Telefon ekranında iki satır, satır başına
# yaklaşık yirmi harf: kırk altı harf iki dolu satır demek.
EN_AZ_HARF = 14
HEDEF_HARF = 34
EN_FAZLA_HARF = 46

# Bir öbek en fazla bu kadar sürüyor. Uzun bir sessizlik boyunca ekranda
# duran yazı, videoyu durmuş gibi gösteriyor.
EN_FAZLA_SANIYE = 3.6

# Cümlenin devamı geldiğini gösteren kelimeler: öbek bunların öncesinde
# bölünüyor, sonrasında değil. "…kurmak, / ama tek başına" doğru;
# "…kurmak, ama / tek başına" yanlış — bağlaç yeni öbeğin başında durmalı.
BAGLAC = {
    "ve", "ama", "ancak", "fakat", "çünkü", "yani", "ya", "veya", "oysa",
    "üstelik", "ki", "eğer", "çünkü", "sonra", "yoksa",
}

# Tek başına ekranda kalmaması gereken kelimeler: bir öbeğin sonuna
# düştüklerinde anlamı taşımıyorlar.
YALNIZ_KALMAZ = BAGLAC | {"bir", "bu", "şu", "o", "da", "de", "en", "çok", "her"}

# Alan adı tek kelimedir; seslendirme onu ikiye ayırıyor.
#
# ElevenLabs kelime zamanlaması döndürürken "astro-va.com" iki parça olarak
# geliyor: "astro-va." ve "com". Aşağısı bunu tek parçaya geri birleştiriyor
# ve bunun iki ayrı sebebi var — biri görülmüş, biri görülmeyi bekliyordu:
#
#   · Bölme puanı noktayla biten her kelimeye "cümle sonu" diye +100 veriyor,
#     yani öbek tam alan adının ortasından kesiliyordu:
#
#         "Kendi ikilinizin sayfası astro-va."
#         "com adresinde duruyor."
#
#   · Kesilmese bile öbek metni kelimeleri boşlukla birleştiriyor, yani
#     ekranda "astro-va. com" yazacaktı.
#
# Videonun en önemli tek satırı adres ve o satır her videoda var: bu, tek bir
# videonun değil bütün hesabın görüntüsü. Birleştirme kaynakta yapılıyor ki
# bölme, satıra sığdırma, çizim ve SRT'nin dördü de tek bir kelime görsün.
UZANTILAR = {"com", "net", "org", "co", "tr", "app", "io"}


def _alan_adlarini_birlestir(
    kelimeler: list[tuple[str, float, float]],
) -> list[tuple[str, float, float]]:
    """Noktayla biten kelimeyi, ardından uzantı geliyorsa ona yapıştırır.

    Süre de birleşiyor: yeni kelimenin başlangıcı ilkinin başlangıcı, bitişi
    ikincisinin bitişi. Altyazı zamanlaması sese kilitli olduğu için bu şart
    -- aksi hâlde adres, söylendiğinden önce ya da sonra ekranda kalırdı.
    """
    birlesik: list[tuple[str, float, float]] = []
    atla = False
    for i, (kelime, bas, bit) in enumerate(kelimeler):
        if atla:
            atla = False
            continue
        if i + 1 < len(kelimeler) and kelime.rstrip().endswith("."):
            sonraki, _, sonraki_bit = kelimeler[i + 1]
            if sonraki.strip(",.!?…:;").lower() in UZANTILAR:
                birlesik.append((kelime.rstrip() + sonraki, bas, sonraki_bit))
                atla = True
                continue
        birlesik.append((kelime, bas, bit))
    return birlesik


@dataclass
class Bolum:
    """Ekranda bir anda duran altyazı öbeği."""

    kelimeler: list[tuple[str, float, float]]
    satirlar: list[list[int]]  # her satırda `kelimeler` listesinin indeksleri
    bas: float
    bit: float

    @property
    def metin(self) -> str:
        return " ".join(k for k, _, _ in self.kelimeler)


def _harf(kelimeler: list[tuple[str, float, float]], bas: int, bit: int) -> int:
    """Verilen aralığın ekrandaki harf uzunluğu (boşluklar dâhil)."""
    return sum(len(kelimeler[i][0]) for i in range(bas, bit)) + (bit - bas - 1)


def _kesme_puani(
    kelimeler: list[tuple[str, float, float]], i: int
) -> float:
    """`i` numaralı kelimeden sonra bölmenin ne kadar doğal olduğu.

    Yüksek puan, oranın cümlenin kendi durakladığı yer olduğu anlamına
    geliyor.
    """
    metin = kelimeler[i][0].rstrip()
    puan = 0.0

    if metin.endswith((".", "!", "?", "…")):
        puan += 100
    elif metin.endswith((",", ";", ":")):
        puan += 60

    # Gerçek sessizlik: seslendirme orada nefes almış.
    if i + 1 < len(kelimeler):
        bosluk = kelimeler[i + 1][1] - kelimeler[i][2]
        puan += min(max(bosluk, 0.0), 0.5) * 90
        # Bağlaç yeni öbeğin başında dursun.
        if kelimeler[i + 1][0].strip(",.!?…").lower() in BAGLAC:
            puan += 35

    # Bağlaçla biten bir öbek yarım duruyor.
    if metin.strip(",.!?…").lower() in YALNIZ_KALMAZ:
        puan -= 55

    return puan


def _bolum_bedeli(kelimeler: list[tuple[str, float, float]], bas: int, bit: int) -> float:
    """Bir öbeğin "ne kadar kötü" olduğu. Küçük olan iyi.

    İki şeyin toplamı: öbeğin hedef uzunluktan sapması ve sonundaki kesmenin
    ne kadar zorlama olduğu. Son öbekte kesme bedeli yok — cümle zaten orada
    bitiyor.
    """
    uzunluk = _harf(kelimeler, bas, bit)
    sure = kelimeler[bit - 1][2] - kelimeler[bas][1]

    if uzunluk > EN_FAZLA_HARF or sure > EN_FAZLA_SANIYE:
        return float("inf")

    bedel = abs(uzunluk - HEDEF_HARF) * 1.2
    if uzunluk < EN_AZ_HARF:
        # Kısa öbek ekranda bir anda gelip gidiyor ve okunmuyor.
        bedel += (EN_AZ_HARF - uzunluk) * 3.0
    if bit - bas == 1:
        # Tek kelimelik öbek: eski sistemin en görünür hatası.
        bedel += 70

    if bit < len(kelimeler):
        bedel += max(0.0, 100 - _kesme_puani(kelimeler, bit - 1)) * 0.55

    return bedel


def bolumle(kelimeler: list[tuple[str, float, float]]) -> list[Bolum]:
    """Kelime zamanlamalarını ekrana gelecek öbeklere ayırır.

    Bölme açgözlü değil: bütün bölünme ihtimalleri arasından toplam bedeli
    en küçük olan seçiliyor. Fark gerçek — açgözlü bölme "…su elementi aynı /
    hızda ilerlemiyor" gibi bir ayrım yapıyordu, çünkü o an için en iyi
    kesmeyi alıp geriye tek kelimelik bir kuyruk bırakıyordu. Bütünü gören
    bir çözüm o kesmeyi baştan seçmiyor.

    Cümle başına kelime sayısı yirmiyi geçmiyor, yani bütün ihtimalleri
    hesaplamak pahalı değil.
    """
    kelimeler = _alan_adlarini_birlestir(kelimeler)
    if not kelimeler:
        return []

    n = len(kelimeler)
    # bedel[i]: i. kelimeden sonuna kadarki en iyi bölünmenin bedeli
    bedel = [float("inf")] * (n + 1)
    kesme = [n] * (n + 1)
    bedel[n] = 0.0

    for bas in range(n - 1, -1, -1):
        for bit in range(bas + 1, n + 1):
            simdi = _bolum_bedeli(kelimeler, bas, bit)
            if simdi == float("inf"):
                break  # daha uzunu da sığmaz
            toplam = simdi + bedel[bit]
            if toplam < bedel[bas]:
                bedel[bas], kesme[bas] = toplam, bit

    sinirlar: list[tuple[int, int]] = []
    yer = 0
    while yer < n:
        sonraki = kesme[yer]
        if sonraki <= yer:  # tavana sığmayan tek kelime; olduğu gibi al
            sonraki = yer + 1
        sinirlar.append((yer, sonraki))
        yer = sonraki

    return [
        Bolum(
            kelimeler=kelimeler[b:s],
            satirlar=[],
            bas=kelimeler[b][1],
            bit=kelimeler[s - 1][2],
        )
        for b, s in sinirlar
    ]


def satirlara_bol(bolum: Bolum, olcu, genislik: float) -> list[list[int]]:
    """Öbeği en fazla iki satıra, dengeli biçimde böler.

    Dengeli: "çok uzun bir satır + tek kelime" yerine iki yakın satır. Göz
    ikinci satıra inerken kısa bir satır bulursa okuma ritmi bozuluyor.
    """
    kelimeler = [k for k, _, _ in bolum.kelimeler]
    if not kelimeler:
        return []

    tam = " ".join(kelimeler)
    if olcu(tam) <= genislik:
        return [list(range(len(kelimeler)))]

    # İki satıra bölerken en dengeli kırılma noktası aranıyor.
    en_iyi, en_iyi_fark = 1, float("inf")
    for kesme in range(1, len(kelimeler)):
        ust = olcu(" ".join(kelimeler[:kesme]))
        alt = olcu(" ".join(kelimeler[kesme:]))
        if ust > genislik or alt > genislik:
            continue
        if abs(ust - alt) < en_iyi_fark:
            en_iyi, en_iyi_fark = kesme, abs(ust - alt)

    if en_iyi_fark == float("inf"):
        # İki satıra sığmıyor: sırayla dolduruluyor (nadir, çok uzun kelime).
        satirlar: list[list[int]] = [[]]
        for i, kelime in enumerate(kelimeler):
            deneme = " ".join(kelimeler[j] for j in satirlar[-1] + [i])
            if satirlar[-1] and olcu(deneme) > genislik:
                satirlar.append([i])
            else:
                satirlar[-1].append(i)
        return satirlar

    return [list(range(en_iyi)), list(range(en_iyi, len(kelimeler)))]
