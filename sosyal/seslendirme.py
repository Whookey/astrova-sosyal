"""Sahne bazlı seslendirme — kelime zamanlamalarıyla birlikte.

Sahne sahne sentezleniyor, tek parça değil: her sahnenin kendi süresi
ölçülebiliyor ve bir sahnenin sentezi başarısız olduğunda tüm anlatım çöpe
gitmiyor.

Asıl mesele kelime zamanlamaları. Videodaki yazı sesin peşinden gidiyor —
konuşulan kelime o anda ekranda vurgulanıyor. Bu, izleyicinin sesi kapalı
izlediğinde bile videoyu takip etmesini sağlıyor ve Reels izleyicilerinin
çoğu sesi kapalı başlatıyor. Zamanlama olmadan yazı ya sesin önünde ya
arkasında kalıyor ve ikisi de amatör duruyor.

İki sağlayıcı var ve ikisi de zamanlama verebiliyor:

  · ElevenLabs — `with-timestamps` ucu harf harf hizalama döndürüyor,
    kelimeler oradan çıkarılıyor. Ses kaydedilmiş insan gibi.
  · edge-tts — ücretsiz; `WordBoundary` olayları kelime kelime zamanlama
    veriyor. Anlatım robotik ama sistem anahtarsız da çalışıyor.

**Duraksama.** Noktalamayla yapılıyor (`metin.duraklama_ekle`); metne SSML
etiketi gönderilmiyor. Bir süre gönderiliyordu ve ElevenLabs onları okuyordu:
ses "on sekiz saniye" diyor, dönen hizalamada `break` ve `/>` parçaları kelime
olarak geliyor, altyazı o hizalamadan üretildiği için ekranda da görünüyordu.
Duraksamasız okunan beş cümle tek bir uzun cümle gibi duyuluyor: model nefes
almıyor, sahne değiştiği anlaşılmıyor ve anlatım "okunmuş" duruyor. Vurgu için
kelimenin öncesine virgül konuyor — insan konuşmasında da vurgu, kelimeden
hemen önce susarak yapılıyor.

İki motor da aynı metni duyuyor; ayrı hazırlanan iki metin, ElevenLabs'ten
edge-tts'e düşüldüğünde ritmin de değişmesi demekti.

**Düşme sırası.** ElevenLabs bir sahnede hata verirse önce etiketsiz metinle
bir kez daha deneniyor; yine olmuyorsa anlatımın tamamı edge-tts ile baştan
üretiliyor. Sahnelerin yarısı bir sesle, yarısı başka bir sesle olan bir video
paylaşılabilir değil — ya hepsi biri, ya hepsi öteki.
"""
from __future__ import annotations

import asyncio
import re
import base64
import json
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .ayar import Ayarlar
from .icerik import Sahne
from .metin import duraklama_ekle, ssml_temizle, vurgu_noktalamasi

TABAN = "https://api.elevenlabs.io/v1"


class SeslendirmeHatasi(RuntimeError):
    pass


@dataclass
class Seslendirme:
    """Bir sahnenin sesi ve içindeki kelimelerin zamanları (sahne başından)."""

    yol: Path
    sure: float
    kelimeler: list[tuple[str, float, float]] = field(default_factory=list)


def sure_olc(yol: Path) -> float:
    """Sahnenin gerçek süresi. Kurgu tahmine göre değil buna göre kesiyor."""
    sonuc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(yol),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(sonuc.stdout.strip())


# ── ElevenLabs ──────────────────────────────────────────────


def _harflerden_kelimeler(
    harfler: list[str], basla: list[float], bit: list[float]
) -> list[tuple[str, float, float]]:
    """Harf hizalamasını kelime zamanlamasına çevirir.

    ElevenLabs harf harf veriyor; ekranda vurgulanan şey kelime. Boşluk ve
    noktalama sınır sayılıyor, noktalama kelimenin sonuna yapıştırılıyor —
    "gerçekte" ile "gerçekte?" ekranda ayrı iki kelime gibi görünmemeli.

    `<break .../>` etiketlerinin harfleri de hizalamada geliyor ve atlanıyor:
    atlanmasaydı altyazıda "break" diye bir kelime belirirdi.
    """
    kelimeler: list[tuple[str, float, float]] = []
    simdiki = ""
    bas = 0.0
    etiket_icinde = False

    for harf, h_bas, h_bit in zip(harfler, basla, bit):
        if harf == "<":
            # Etiket başlıyor: o ana kadar biriken kelime kapanmalı, yoksa
            # etiketten sonraki harfler ona yapışıyor.
            if simdiki:
                kelimeler.append((simdiki, bas, h_bas))
                simdiki = ""
            etiket_icinde = True
            continue
        if etiket_icinde:
            etiket_icinde = harf != ">"
            continue
        if harf.isspace():
            if simdiki:
                kelimeler.append((simdiki, bas, h_bas))
                simdiki = ""
            continue
        if not simdiki:
            bas = h_bas
        simdiki += harf

    if simdiki:
        kelimeler.append((simdiki, bas, bit[-1] if bit else bas))

    # Son bir süzgeç: etiket kırıntısı gibi görünen kelimeler atılıyor.
    #
    # Yukarıdaki `<` ... `>` atlaması, etiketin tamamı hizalamada göründüğünde
    # çalışıyor. ElevenLabs metni normalleştirirken `<` işaretini düşürüyor ve
    # geriye başı kesilmiş bir kalıntı kalıyor: `break`, `time="0.18s"`, `/>`.
    # Bunlar ekrana kelime olarak çıkıyordu.
    #
    # Artık etiket hiç gönderilmiyor, yani bu süzgecin iş görmesi beklenmiyor.
    # Yine de duruyor: altyazıya sızan bir kırıntının bedeli, gereksiz bir
    # kontrolün bedelinden çok daha yüksek.
    return [k for k in kelimeler if not _etiket_kirintisi(k[0])]


def _etiket_kirintisi(kelime: str) -> bool:
    temiz = kelime.strip().lower()
    if not temiz:
        return True
    if temiz in {"break", "/>", ">", "<break", "/"}:
        return True
    if temiz.startswith("time=") or temiz.endswith("/>"):
        return True
    # `0.18s` — etiketin süresinin tek başına kalmış hâli. Anlatımda ondalıklı
    # saniye geçmiyor; geçseydi "on sekiz saniye" diye yazılırdı.
    return bool(re.fullmatch(r"\d+[.,]\d+s", temiz))


def _seslendirilecek(sahne: Sahne, ayarlar: Ayarlar) -> str:
    """Seslendirmeye gidecek metin.

    Etiket yok. Bir süre `<break time="0.30s" />` gönderiliyordu; ElevenLabs
    bunu SSML olarak işlemiyor, metin sanıp okuyordu — ses "on sekiz saniye"
    diyor, dönen hizalamada `break` ve `/>` parçaları kelime olarak geliyor ve
    altyazı o hizalamadan üretildiği için ekranda da görünüyorlardı.

    Duraksama artık noktalamayla. Son satırdaki temizlik bir güvenlik ağı:
    metnin içine başka bir yerden etiket kırıntısı sızarsa seslendirmeye
    ulaşmasın.
    """
    if not ayarlar.duraklama:
        return ssml_temizle(sahne.konusma)
    hazir = vurgu_noktalamasi(sahne.konusma, list(sahne.vurgular))
    return ssml_temizle(duraklama_ekle(hazir))


def _elevenlabs(metin: str, ayarlar: Ayarlar, hedef: Path) -> Seslendirme:
    govde = json.dumps(
        {
            "text": metin,
            # multilingual_v2 Türkçeyi tanıyor; turbo modeller hızlı ama
            # Türkçe telaffuzda gözle görülür şekilde daha kötü.
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                # Kararlılık düşük olduğunda anlatım daha canlı ama cümleden
                # cümleye tonu kayıyor; 0.42 sosyal medya için iyi bir orta yol.
                "stability": 0.42,
                "similarity_boost": 0.8,
                # Biraz abartılı bir anlatım: Reels'te düz okuma dinlenmiyor.
                "style": 0.35,
                "use_speaker_boost": True,
                # Anlatım hızı. Varsayılan 1.0 ile ölçülen tempo dakikada
                # ~142 kelimeydi; Türkçe kelimeler uzun ve o tempoda cümlenin
                # sonu, başı anlaşılmadan geliyor. Hedef kitle her yaştan.
                "speed": ayarlar.elevenlabs_hiz,
            },
        }
    ).encode("utf-8")

    adres = (
        f"{TABAN}/text-to-speech/{ayarlar.elevenlabs_ses}/with-timestamps"
        "?output_format=mp3_44100_128"
    )
    istek = urllib.request.Request(adres, data=govde, method="POST")
    istek.add_header("xi-api-key", ayarlar.elevenlabs_anahtar)
    istek.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(istek, timeout=180) as cevap:
            sonuc = json.loads(cevap.read().decode("utf-8"))
    except urllib.error.HTTPError as hata:
        ayrinti = hata.read().decode("utf-8", "replace")[:300]
        raise SeslendirmeHatasi(f"ElevenLabs {hata.code}: {ayrinti}") from hata

    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_bytes(base64.b64decode(sonuc["audio_base64"]))

    hiza = sonuc.get("alignment") or {}
    kelimeler = _harflerden_kelimeler(
        hiza.get("characters", []),
        hiza.get("character_start_times_seconds", []),
        hiza.get("character_end_times_seconds", []),
    )
    return Seslendirme(hedef, sure_olc(hedef), kelimeler)


# ── edge-tts ────────────────────────────────────────────────


async def _edge(metin: str, ayarlar: Ayarlar, hedef: Path) -> Seslendirme:
    import edge_tts

    iletisim = edge_tts.Communicate(metin, ayarlar.seslendirme, rate=ayarlar.ses_hizi)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    kelimeler: list[tuple[str, float, float]] = []

    with open(hedef, "wb") as dosya:
        async for parca in iletisim.stream():
            if parca["type"] == "audio":
                dosya.write(parca["data"])
            elif parca["type"] == "WordBoundary":
                # edge-tts 100 nanosaniye biriminde veriyor.
                bas = parca["offset"] / 10_000_000
                sure = parca["duration"] / 10_000_000
                kelimeler.append((parca["text"], bas, bas + sure))

    if not hedef.exists() or hedef.stat().st_size < 512:
        raise SeslendirmeHatasi(f"Ses üretilemedi: {metin[:40]}…")

    return Seslendirme(hedef, sure_olc(hedef), kelimeler)


# ── Ortak ───────────────────────────────────────────────────


def _zamansizsa_dagit(seslendirme: Seslendirme, metin: str) -> Seslendirme:
    """Zamanlama gelmediyse kelimeleri süreye eşit dağıtır.

    Kaba bir tahmin ama yazının hiç hareket etmemesinden iyi: sağlayıcı
    hizalama döndürmediğinde video sessizce eski statik hâline dönmesin.
    """
    if seslendirme.kelimeler:
        return seslendirme

    parcalar = metin.split()
    if not parcalar:
        return seslendirme

    pay = seslendirme.sure / len(parcalar)
    seslendirme.kelimeler = [
        (kelime, i * pay, (i + 1) * pay) for i, kelime in enumerate(parcalar)
    ]
    return seslendirme


def _edge_ile(sahneler: list[Sahne], ayarlar: Ayarlar, klasor: Path) -> list[Seslendirme]:
    cikti: list[Seslendirme] = []

    async def tumu() -> None:
        for sira, sahne in enumerate(sahneler):
            hedef = klasor / f"ses-{sira:02d}.mp3"
            # İki motor da aynı metni duyuyor. Ayrı hazırlanan iki metin,
            # ElevenLabs'ten edge-tts'e düşüldüğünde anlatımın ritminin de
            # değişmesi demekti.
            duz = _seslendirilecek(sahne, ayarlar)
            ses = await _edge(duz, ayarlar, hedef)
            cikti.append(_zamansizsa_dagit(ses, duz))

    asyncio.run(tumu())
    return cikti


def sahneleri_seslendir(
    sahneler: list[Sahne], ayarlar: Ayarlar, klasor: Path
) -> list[Seslendirme]:
    klasor.mkdir(parents=True, exist_ok=True)

    if not ayarlar.elevenlabs_anahtar:
        return _edge_ile(sahneler, ayarlar, klasor)

    cikti: list[Seslendirme] = []
    try:
        for sira, sahne in enumerate(sahneler):
            hedef = klasor / f"ses-{sira:02d}.mp3"
            # Etiket gönderilmediği için "etiketi reddetti" diye bir hata da
            # kalmadı; buradaki yeniden deneme dalı onun içindi.
            ses = _elevenlabs(_seslendirilecek(sahne, ayarlar), ayarlar, hedef)
            cikti.append(_zamansizsa_dagit(ses, sahne.konusma))
    except SeslendirmeHatasi as hata:
        # Yarısı bir sesle, yarısı başka bir sesle olan bir video
        # paylaşılamaz: anlatımın tamamı baştan üretiliyor.
        print(f"  · ElevenLabs kullanılamadı ({hata}); anlatım edge-tts ile üretiliyor.")
        return _edge_ile(sahneler, ayarlar, klasor)

    return cikti
