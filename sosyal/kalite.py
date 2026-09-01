"""Render sonrası kalite denetimi.

Otomatik bir sistemin en tehlikeli hâli, bozuk bir çıktıyı sessizce
paylaşmasıdır: sesi olmayan bir video, yarısı siyah bir kare, yanlış
çözünürlük. Hiçbiri üretim sırasında hata vermiyor — ffmpeg dosyayı yazıyor,
Instagram kabul ediyor, video yayına giriyor ve sorun ancak biri izlediğinde
görülüyor.

Bu yüzden yayından önce dosyaya bakılıyor:

  · dosya var mı ve makul büyüklükte mi
  · çözünürlük 1080x1920, kare hızı 30, kodek H.264 mü
  · ses var mı, doğru kodekte mi, süresi videoyla uyuşuyor mu
  · ses tepe seviyesi kırpılıyor mu (0 dB'ye dayanmış mı)
  · sesin tamamı sessizlik mi
  · videonun içinde tamamen siyah bölüm var mı
  · örneklenen kareler gerçekten dolu mu (boş kare üretilmiş olabilir)

Denetim sorun listesi döndürüyor. Liste boşsa video yayına uygun; değilse
sebep yazılı ve yayın yapılmıyor — bozuk bir videoyu paylaşmak, o gün hiç
paylaşmamaktan kötü.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

BEKLENEN_GENISLIK = 1080
BEKLENEN_YUKSEKLIK = 1920
BEKLENEN_KARE_HIZI = 30

# Reels için makul süre aralığı. Altında video anlatamıyor, üstünde
# tamamlanma oranı düşüyor.
EN_KISA_SN = 12.0
EN_UZUN_SN = 48.0

# Ses tepe seviyesi bunun üstündeyse kırpılma riski var (dBFS).
TEPE_SINIRI = -0.5
# Ortalama seviye bunun altındaysa video pratikte sessiz.
SESSIZLIK_SINIRI = -50.0


def _ffprobe(video: Path) -> dict:
    sonuc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_name,codec_type,width,height,r_frame_rate,duration",
            "-show_entries", "format=duration,size,bit_rate",
            "-of", "json", str(video),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(sonuc.stdout)


def _ses_olcumu(video: Path) -> tuple[float, float]:
    """Ses tepe ve ortalama seviyesi (dBFS). Ölçülemezse (0, 0)."""
    sonuc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(video), "-af", "volumedetect",
         "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    tepe = ortalama = 0.0
    for satir in sonuc.stderr.splitlines():
        if "max_volume:" in satir:
            tepe = float(satir.split("max_volume:")[1].strip().split()[0])
        elif "mean_volume:" in satir:
            ortalama = float(satir.split("mean_volume:")[1].strip().split()[0])
    return tepe, ortalama


def _siyah_bolumler(video: Path) -> list[str]:
    """Tamamen siyah bölümlerin başlangıç saniyeleri."""
    sonuc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(video),
         "-vf", "blackdetect=d=0.4:pix_th=0.06", "-an", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    bulunanlar = []
    for satir in sonuc.stderr.splitlines():
        if "black_start" in satir:
            bulunanlar.append(satir.strip())
    return bulunanlar


def _kare_doluluk(video: Path, saniye: float) -> float:
    """Bir karenin ortalama parlaklığı (0-1). Boş kare üretimini yakalıyor."""
    sonuc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(saniye),
         "-i", str(video), "-frames:v", "1", "-vf", "scale=64:114,format=gray",
         "-f", "rawvideo", "-"],
        capture_output=True,
    )
    ham = sonuc.stdout
    if not ham:
        return -1.0
    return sum(ham) / len(ham) / 255


def denetle(video: Path, beklenen_sure: float | None = None) -> list[str]:
    """Videoyu denetler; sorun listesi döner (boşsa video temiz)."""
    sorunlar: list[str] = []

    if not video.exists():
        return ["Video dosyası yok"]
    boyut = video.stat().st_size
    if boyut < 200_000:
        return [f"Video dosyası çok küçük: {boyut} bayt"]

    try:
        bilgi = _ffprobe(video)
    except (subprocess.CalledProcessError, json.JSONDecodeError) as hata:
        return [f"Video okunamadı: {hata}"]

    video_akis = next(
        (a for a in bilgi.get("streams", []) if a.get("codec_type") == "video"), None
    )
    ses_akis = next(
        (a for a in bilgi.get("streams", []) if a.get("codec_type") == "audio"), None
    )

    if video_akis is None:
        sorunlar.append("Görüntü akışı yok")
    else:
        if (video_akis.get("width"), video_akis.get("height")) != (
            BEKLENEN_GENISLIK,
            BEKLENEN_YUKSEKLIK,
        ):
            sorunlar.append(
                f"Çözünürlük {video_akis.get('width')}x{video_akis.get('height')}, "
                f"beklenen {BEKLENEN_GENISLIK}x{BEKLENEN_YUKSEKLIK}"
            )
        if video_akis.get("codec_name") != "h264":
            sorunlar.append(f"Görüntü kodeki {video_akis.get('codec_name')}, beklenen h264")
        oran = video_akis.get("r_frame_rate", "0/1")
        try:
            pay, payda = (int(p) for p in oran.split("/"))
            fps = pay / payda if payda else 0
        except ValueError:
            fps = 0
        if abs(fps - BEKLENEN_KARE_HIZI) > 0.5:
            sorunlar.append(f"Kare hızı {fps:.2f}, beklenen {BEKLENEN_KARE_HIZI}")

    if ses_akis is None:
        sorunlar.append("Ses akışı yok")
    elif ses_akis.get("codec_name") != "aac":
        sorunlar.append(f"Ses kodeki {ses_akis.get('codec_name')}, beklenen aac")

    sure = float(bilgi.get("format", {}).get("duration") or 0)
    if sure < EN_KISA_SN:
        sorunlar.append(f"Video çok kısa: {sure:.1f} sn")
    elif sure > EN_UZUN_SN:
        sorunlar.append(f"Video çok uzun: {sure:.1f} sn")
    if beklenen_sure and abs(sure - beklenen_sure) > 1.5:
        sorunlar.append(
            f"Süre beklenenden sapıyor: {sure:.1f} sn (beklenen {beklenen_sure:.1f})"
        )

    if ses_akis is not None:
        tepe, ortalama = _ses_olcumu(video)
        if tepe > TEPE_SINIRI:
            sorunlar.append(f"Ses kırpılıyor olabilir: tepe {tepe:.1f} dB")
        if ortalama < SESSIZLIK_SINIRI:
            sorunlar.append(f"Ses neredeyse sessiz: ortalama {ortalama:.1f} dB")

    siyahlar = _siyah_bolumler(video)
    if siyahlar:
        sorunlar.append(f"Siyah bölüm bulundu: {siyahlar[0]}")

    # Örnekleme: başta, ortada ve sonda kareler gerçekten dolu mu.
    for oran in (0.08, 0.5, 0.92):
        doluluk = _kare_doluluk(video, sure * oran)
        if doluluk < 0:
            sorunlar.append(f"{oran:.0%} anında kare okunamadı")
        elif doluluk < 0.012:
            sorunlar.append(f"{oran:.0%} anındaki kare neredeyse boş")

    return sorunlar


# ── Senaryo ve kurgu denetimi ───────────────────────────────
#
# Dosya denetimi videonun **teknik** olarak izlenebilir olduğunu söylüyor:
# çözünürlük doğru, ses var, kare boş değil. Söylemediği şey videonun
# **okunabilir** olduğu — altyazının Instagram'ın arayüzü altında kalıp
# kalmadığı, bir sahnede dört satır yazı olup olmadığı, kancanın gerçekten
# başta olup olmadığı.
#
# Bu denetimler render'dan önce çalışıyor ve ffmpeg istemiyor. Bir sahnede
# taşan yazıyı üç dakikalık render'dan sonra bulmak, o üç dakikayı iki kez
# harcamak demek.


def senaryo_denetle(gonderi) -> list[str]:
    """Senaryonun kurgusal denetimi: kanca başta mı, çağrı sonda mı, tek mi.

    `gonderi` bir `icerik.Gonderi`. Tür ipucu yazılmadı çünkü `kalite` modülü
    `icerik`i içe aktarmıyor: içerik motoru render'ı, render motoru içeriği
    biliyor ve üçüncü bir bağ, iki tarafın da tek başına denenmesini
    zorlaştırırdı.
    """
    from .icerik import CAGRI, KANCA
    from .kanca import klise_mi

    sorunlar: list[str] = []
    sahneler = gonderi.sahneler
    if not sahneler:
        return ["Senaryoda sahne yok"]

    if sahneler[0].tur != KANCA:
        sorunlar.append("İlk sahne kanca değil")
    else:
        klise = klise_mi(sahneler[0].konusma)
        if klise:
            sorunlar.append(f"Kanca yorulmuş kalıpla başlıyor: '{klise}'")

    cagrilar = [i for i, s in enumerate(sahneler) if s.tur == CAGRI]
    if not cagrilar:
        sorunlar.append("Çağrı sahnesi yok")
    elif len(cagrilar) > 1:
        sorunlar.append(f"Birden fazla çağrı sahnesi ({len(cagrilar)})")
    elif cagrilar[0] != len(sahneler) - 1:
        sorunlar.append("Çağrı son sahnede değil")

    # Videoda tek ana fikir (§26): aynı görselin arka arkaya gelmesi ve bir
    # görselin ikiden fazla kullanılması `gorselleri_cesitle` tarafından
    # engelleniyor. Burada sonucu doğrulanıyor — sessizce bozulmuş bir kural,
    # hiç konmamış bir kuraldan kötü.
    gorseller = [s.gorsel for s in sahneler]
    for onceki, sonraki in zip(gorseller, gorseller[1:]):
        if onceki == sonraki:
            sorunlar.append(f"Arka arkaya aynı görsel: {onceki}")
            break
    if len(set(gorseller)) < 3 and len(gorseller) >= 5:
        sorunlar.append(f"Görsel çeşitliliği yetersiz: {len(set(gorseller))} farklı")

    if gonderi.hedef_nesnesi is None or not gonderi.hedef:
        sorunlar.append("Hedef adres yok")

    aciklama = gonderi.aciklama or ""
    if gonderi.hedef_nesnesi is not None and gonderi.hedef_nesnesi.yazili not in aciklama:
        sorunlar.append("Açıklamada adres geçmiyor")
    if len(gonderi.etiketler) > 12:
        sorunlar.append(f"Çok fazla etiket: {len(gonderi.etiketler)}")

    return sorunlar


# Bir öbekte en fazla kaç satır. Üçüncü satır altyazı bloğunu sahne
# görselinin üstüne taşıyor; dördüncüsü ekranın ortasına çıkıyor.
EN_FAZLA_SATIR = 3

# Bir sahnede kelimeler arasında kabul edilebilir en uzun sessizlik. Bunun
# üstü, seslendirmenin takıldığı ya da hizalamanın kaydığı anlamına geliyor.
EN_UZUN_SESSIZLIK = 1.6

# Kancanın bitmesi gereken an. Reels'te karar ilk saniyelerde veriliyor;
# altıncı saniyede hâlâ giriş yapan bir video kaydırılmış oluyor.
KANCA_SINIRI = 6.0


def kurgu_denetle(sahneleyici, gonderi) -> list[str]:
    """Render'dan önceki denetim: altyazı yerleşimi, ses-altyazı uyumu, ritim.

    `sahneleyici` bir `animasyon.Sahneleyici`; sahnelerin gerçek süreleri ve
    ekranda duracak öbekler burada hazır. Sorun bulunursa video hiç
    render edilmiyor.
    """
    from .animasyon import (
        ALTYAZI_TABAN,
        KENAR,
        PARILTI_PAYI,
        SAG_PAY,
        SATIR_ARALIGI,
    )
    from .ayar import GENISLIK
    from .icerik import CAGRI

    sorunlar: list[str] = []
    sag_sinir = GENISLIK - SAG_PAY

    for sira, gorunum in enumerate(sahneleyici.gorunumler):
        sure = gorunum.ses.sure
        if not gorunum.bolumler:
            sorunlar.append(f"{sira}. sahnenin altyazısı yok")
            continue

        for bolum in gorunum.bolumler:
            satir = max(1, round(bolum.yukseklik / SATIR_ARALIGI))
            if satir > EN_FAZLA_SATIR:
                sorunlar.append(f"{sira}. sahnede {satir} satırlık öbek: '{bolum.yazi[:32]}…'")
            if ALTYAZI_TABAN - bolum.yukseklik < 900:
                sorunlar.append(f"{sira}. sahnede altyazı güvenli alanın dışına çıkıyor")
            for kelime in bolum.kelimeler:
                sol = KENAR + kelime.x + PARILTI_PAYI
                sag = sol + kelime.sade.width - 2 * PARILTI_PAYI
                if sol < KENAR - 2 or sag > sag_sinir + 2:
                    sorunlar.append(f"{sira}. sahnede yazı kenara taşıyor")
                    break

        son = gorunum.bolumler[-1]
        if son.bas > sure + 0.25:
            sorunlar.append(f"{sira}. sahnede altyazı sesten sonra başlıyor")

        kelimeler = gorunum.ses.kelimeler
        if kelimeler:
            # Konuşma ile sahne süresi arasındaki fark: hizalama kaydıysa
            # altyazı sesin önünden ya da arkasından gidiyor.
            if kelimeler[-1][2] > sure + 0.4:
                sorunlar.append(f"{sira}. sahnede kelime zamanı sesi aşıyor")
            for onceki, sonraki in zip(kelimeler, kelimeler[1:]):
                if sonraki[1] - onceki[2] > EN_UZUN_SESSIZLIK:
                    sorunlar.append(f"{sira}. sahnede {sonraki[1] - onceki[2]:.1f} sn sessizlik")
                    break

    toplam = sahneleyici.toplam
    if sahneleyici.baslangiclar:
        kanca_biti = sahneleyici.baslangiclar[0] + sahneleyici.gorunumler[0].ses.sure
        if kanca_biti > KANCA_SINIRI:
            sorunlar.append(f"Kanca {kanca_biti:.1f} saniye sürüyor (sınır {KANCA_SINIRI})")

        cagri_yeri = [
            i for i, g in enumerate(sahneleyici.gorunumler) if g.sahne.tur == CAGRI
        ]
        if cagri_yeri and toplam > 0:
            bas = sahneleyici.baslangiclar[cagri_yeri[0]]
            if bas / toplam < 0.6:
                sorunlar.append(f"Çağrı videonun %{bas / toplam * 100:.0f}'inde başlıyor")

    return sorunlar
