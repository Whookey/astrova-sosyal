"""Sahne bazlı seslendirme — edge-tts.

Sahne sahne sentezleniyor, tek parça değil. İki sebep: her sahnenin kendi süresi
ölçülebiliyor (video kurgusu bu süreleri kullanıyor) ve bir sahnenin sentezi
başarısız olduğunda tüm anlatım çöpe gitmiyor.

edge-tts ücretsiz ve kredi harcamıyor; günde bir video için ElevenLabs'in
karakter başına ücretini ödemenin karşılığı yok. ELEVENLABS_API_KEY girilirse
yine de o kullanılır — kayıtlı sesin farkı uzun videolarda hissediliyor, otuz
saniyelik bir Reels'te neredeyse hiç.
"""
from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

from .ayar import Ayarlar
from .icerik import Sahne


class SeslendirmeHatasi(RuntimeError):
    pass


async def _sentezle(metin: str, ses: str, hiz: str, hedef: Path) -> None:
    import edge_tts

    iletisim = edge_tts.Communicate(metin, ses, rate=hiz)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    with open(hedef, "wb") as dosya:
        async for parca in iletisim.stream():
            if parca["type"] == "audio":
                dosya.write(parca["data"])

    if not hedef.exists() or hedef.stat().st_size < 512:
        raise SeslendirmeHatasi(f"Ses üretilemedi: {metin[:40]}…")


def sure_olc(yol: Path) -> float:
    """Sahnenin gerçek süresi. Video kurgusu tahmine göre değil buna göre kesiyor."""
    sonuc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(yol),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(sonuc.stdout.strip())


def sahneleri_seslendir(
    sahneler: list[Sahne], ayarlar: Ayarlar, klasor: Path
) -> list[tuple[Path, float]]:
    """Her sahne için bir ses dosyası ve süresi döner."""
    klasor.mkdir(parents=True, exist_ok=True)
    cikti: list[tuple[Path, float]] = []

    async def tumu() -> None:
        for sira, sahne in enumerate(sahneler):
            hedef = klasor / f"ses-{sira:02d}.mp3"
            await _sentezle(sahne.konusma, ayarlar.seslendirme, ayarlar.ses_hizi, hedef)
            cikti.append((hedef, sure_olc(hedef)))

    asyncio.run(tumu())
    return cikti
