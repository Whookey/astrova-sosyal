"""İçerik hafızası: sistemin daha önce ne anlattığını bilmesi.

Günde üç video üreten bir sistemin en kolay düştüğü hata, aynı şeyi farklı
cümlelerle tekrar anlatmak. Site günün verisini veriyor ama formatlar
dönüyor; iki gün üst üste "Oğlak ve Koç uyumu" çıkması ya da aynı gün iki
videonun aynı burcu anlatması tesadüf değil, sıradan bir ihtimal.

Burada iki şey tutuluyor:

  · **Konu** — "uyum:capricorn-aries" gibi bir anahtar. Aynı konu son
    günlerde işlendiyse o format o gün atlanıyor.
  · **Cümlelerin izi** — anlatılan cümlelerin kelime kökleri. Konu farklı
    olsa bile anlatılan şey aynıysa benzerlik oranı bunu yakalıyor.

Hafıza tek bir JSON dosyası. Veritabanı gerekmiyor: kayıt günde üç satır ve
sorulan tek soru "bunu yakın zamanda anlattık mı".
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from .metin import imza

# Kaç gün geriye bakılıyor. Bir konunun bir hafta sonra tekrar işlenmesi
# normal — akışta aynı kişiye denk gelme ihtimali zaten düşük; iki gün
# arayla tekrar etmesi değil.
PENCERE_GUN = 6

# İki videonun aynı sayılması için gereken kelime örtüşmesi.
BENZERLIK_ESIGI = 0.62

# Dosya sınırsız büyümesin: altmış günden eskisi silinir.
SAKLAMA_GUN = 60

# Bir kancanın ya da çağrının tekrar kullanılabilmesi için geçmesi gereken
# gün. Konu penceresinden (6 gün) uzun: aynı konuyu bir hafta sonra yeniden
# işlemek normal, aynı cümleyle başlamak değil. Üç hafta, günde üç videoda
# altmış bir videoya denk düşüyor ve banka o kadar cümle taşıyor.
VARYANT_PENCERESI = 21


class Hafiza:
    """Üretilen videoların kaydı ve "bunu daha önce anlattık mı" sorusu."""

    def __init__(self, yol: Path) -> None:
        self.yol = yol
        self.kayitlar: list[dict] = self._oku()

    def _oku(self) -> list[dict]:
        if not self.yol.exists():
            return []
        try:
            veri = json.loads(self.yol.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # Bozuk hafıza yüzünden üretim durmamalı: en kötü ihtimalle bir
            # konu tekrar işlenir.
            return []
        return veri if isinstance(veri, list) else []

    def _yaz(self) -> None:
        sinir = (date.today() - timedelta(days=SAKLAMA_GUN)).isoformat()
        self.kayitlar = [k for k in self.kayitlar if k.get("tarih", "") >= sinir]
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        self.yol.write_text(
            json.dumps(self.kayitlar, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # ── Sorgu ───────────────────────────────────────────────

    def _yakin_kayitlar(self, tarih: str) -> list[dict]:
        try:
            bugun = date.fromisoformat(tarih)
        except ValueError:
            return self.kayitlar
        sinir = (bugun - timedelta(days=PENCERE_GUN)).isoformat()
        return [k for k in self.kayitlar if sinir <= k.get("tarih", "") <= tarih]

    def konu_islendi_mi(self, tarih: str, konu: str) -> bool:
        """Bu konu son günlerde anlatıldı mı."""
        if not konu:
            return False
        return any(k.get("konu") == konu for k in self._yakin_kayitlar(tarih))

    def benzerlik(self, tarih: str, metinler: list[str]) -> float:
        """Yeni senaryonun son günlerdeki videolara en yüksek benzerliği.

        Kelime kökleri karşılaştırılıyor: aynı bilgiyi başka cümlelerle
        anlatan iki video da yakalanıyor, birebir kopya olmasına gerek yok.
        """
        yeni = set()
        for metin in metinler:
            yeni |= imza(metin)
        if not yeni:
            return 0.0

        en_yuksek = 0.0
        for kayit in self._yakin_kayitlar(tarih):
            eski = set(kayit.get("kokler", []))
            if not eski:
                continue
            oran = len(yeni & eski) / len(yeni)
            en_yuksek = max(en_yuksek, oran)
        return en_yuksek

    def cok_benziyor(self, tarih: str, konu: str, metinler: list[str]) -> str:
        """Tekrar sebebi varsa açıklamasını, yoksa boş dize döner."""
        if self.konu_islendi_mi(tarih, konu):
            return f"'{konu}' konusu son {PENCERE_GUN} günde zaten işlendi"
        oran = self.benzerlik(tarih, metinler)
        if oran >= BENZERLIK_ESIGI:
            return f"son videolarla benzerlik %{oran * 100:.0f}"
        return ""

    # ── Kayıt ───────────────────────────────────────────────

    def kaydet(
        self,
        tarih: str,
        format_: str,
        konu: str,
        baslik: str,
        metinler: list[str],
        gonderi_id: str = "",
        kimlik: dict | None = None,
    ) -> None:
        """Yayımlanan videoyu hafızaya alır.

        `kimlik` ölçüm alanları (`kimlik.Kimlik.sozluk`). Varyantların burada
        durması gerekiyor: hangi kancanın ne zaman kullanıldığı ancak içerik
        kaydında yazılıysa "üç haftadır kullanılmamış kancalar" sorusu
        cevaplanabiliyor. Performans ayrı dosyada (`performans.json`) — burası
        ne anlatıldığını, orası ne getirdiğini tutuyor.
        """
        kokler: set[str] = set()
        for metin in metinler:
            kokler |= imza(metin)
        kayit = {
            "tarih": tarih,
            "format": format_,
            "konu": konu,
            "baslik": baslik,
            "kokler": sorted(kokler),
            "gonderi_id": gonderi_id,
        }
        if kimlik:
            kayit["kimlik"] = kimlik
        self.kayitlar.append(kayit)
        self._yaz()

    # ── Varyant geçmişi ─────────────────────────────────────

    def kullanilmis(self, alan: str, tarih: str, pencere: int = VARYANT_PENCERESI) -> dict[str, str]:
        """Bir varyant alanının son kullanım tarihleri: {değer: en son tarih}.

        `alan` kimlik sözlüğündeki anahtar ("hook_variant", "cta_variant").
        Dönen sözlük seçim tarafında iki işe yarıyor: pencere içindekiler
        elenirken, hepsi elendiğinde de en eskisi geri çağrılırken.
        """
        try:
            bugun = date.fromisoformat(tarih)
        except ValueError:
            return {}
        sinir = (bugun - timedelta(days=pencere)).isoformat()
        cikti: dict[str, str] = {}
        for kayit in self.kayitlar:
            gun = kayit.get("tarih", "")
            deger = (kayit.get("kimlik") or {}).get(alan, "")
            if not deger or gun < sinir or gun > tarih:
                continue
            if deger not in cikti or gun > cikti[deger]:
                cikti[deger] = gun
        return cikti

    def gun_kayitlari(self, tarih: str) -> list[dict]:
        """O güne ait kayıtlar — aynı gün aynı formatı iki kez üretmemek için."""
        return [k for k in self.kayitlar if k.get("tarih") == tarih]

    def son_amaclar(self, tarih: str, adet: int = 6) -> list[str]:
        """Son yayımlanan videoların amaçları, yeniden eskiye.

        Planlayıcı buna bakıyor: üç gün üst üste aynı amaçla üretmek, hesabın
        tek bir şey isteyen bir panoya dönmesi demek.
        """
        sirali = sorted(self.kayitlar, key=lambda k: k.get("tarih", ""), reverse=True)
        amaclar = [(k.get("kimlik") or {}).get("intent", "") for k in sirali]
        return [a for a in amaclar if a][:adet]

    def paylasildi_mi(self, tarih: str, format_: str) -> str:
        """O gün o format paylaşıldıysa gönderi kimliği, yoksa boş dize.

        Günde üç görev çalışıyor ve bir görevin elle tekrar çalıştırılması
        ya da yarıda kalıp yeniden denenmesi mümkün; aynı videonun iki kez
        paylaşılmasını engelleyen tek şey bu kayıt.
        """
        for kayit in self.kayitlar:
            if (
                kayit.get("tarih") == tarih
                and kayit.get("format") == format_
                and kayit.get("gonderi_id")
            ):
                return str(kayit["gonderi_id"])
        return ""
