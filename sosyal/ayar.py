"""Yapılandırma ve yollar.

Tek yerde toplanmasının sebebi, sistemin iki farklı olgunlukta çalışabilmesi:
Instagram anahtarları yokken de her gün gönderiyi üretip `cikti/` altına
yazıyor, anahtarlar girildiği anda aynı üretim doğrudan yayına gidiyor. Hangi
modda olduğu tek bir yerden okunuyor ki "neden paylaşmadı" sorusunun cevabı
kodun içinde aranmasın.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
CIKTI = KOK / "cikti"
FONTLAR = KOK / "varliklar" / "fontlar"

# ── Palet: koyu neon ────────────────────────────────────────
#
# Zemin sitenin paletinden geliyor (app/globals.css) — paylaşım siteye
# benzemezse tıklayan kişi başka bir yere geldiğini sanıyor ve marka
# tanınırlığı birikmiyor. Ama telefonda, akışın içinde, sitenin sakin moru
# donuk kalıyor: yanındaki videolar doygun renklerle geçerken sönük bir kare
# göz tarafından "eski" okunuyor ve parmak kaymaya devam ediyor.
#
# Çözüm zemini koyulaştırmak ve vurguyu neona çıkarmak: derin uzay mavisiyle
# koyu mor arasında bir zemin, üstünde yalnızca birkaç yerde kullanılan
# yüksek doygunluklu neon. Neon her yerde olursa neon olmuyor — vurgulanan
# kelime, çark ve marka dışında hiçbir şey bu tonlarda değil.
ARKA = (6, 5, 20)          # neredeyse siyah, mora çalan
ARKA_MOR = (40, 14, 88)    # koyu mor — üst bölge
ARKA_MAVI = (8, 20, 72)    # derin uzay mavisi — alt bölge
ARKA_ACIK = ARKA_MOR       # eski ad, geriye dönük

METIN = (246, 243, 255)
METIN_SOLUK = (168, 160, 208)

NEON_MOR = (170, 92, 255)
NEON_MAVI = (58, 168, 255)
NEON_CAM = (98, 238, 255)   # camgöbeği — konuşulan kelime bu renkte
NEON_PEMBE = (255, 96, 190)
ALTIN = (245, 205, 118)     # sitenin ikinci rengi; adres ve çarkın imleci

MOR = NEON_MOR              # eski adlar, geriye dönük
MOR_ACIK = (200, 158, 255)

# Instagram Reels: 1080x1920, en fazla 90 sn. Bizim videolar 25-40 sn —
# tamamlanma oranı Reels'te en ağır sinyal ve kısa video onu kolay tutturuyor.
GENISLIK = 1080
YUKSEKLIK = 1920
KARE_HIZI = 30

# Kareler videodan %10 büyük çiziliyor. Sebebi kurgudaki yavaş kamera
# gezinmesi: sabit bir görüntüde kayıp giden Reels izleyicisi, hafifçe hareket
# eden aynı görüntüde kalıyor. Hareket kırpma ile yapılıyor ve kırpılacak pay
# olmadan görüntüyü büyütmek gerekirdi — büyütülen yazı da bulanıklaşırdı.
CIZIM_GENISLIK = int(GENISLIK * 1.1)
CIZIM_YUKSEKLIK = int(YUKSEKLIK * 1.1)


def _env_dosyasi_yukle() -> None:
    """`.env` dosyasını process ortamına alır. Dış bağımlılık istemiyor."""
    yol = KOK / ".env"
    if not yol.exists():
        return
    for satir in yol.read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#") or "=" not in satir:
            continue
        anahtar, _, deger = satir.partition("=")
        os.environ.setdefault(anahtar.strip(), deger.strip())


_env_dosyasi_yukle()


def _ondalik(ham: str, yedek: float) -> float:
    """Ortam degiskeninden ondalik okur; bozuksa yedege duser.

    Ayarin bozuk yazilmasi (`0,92` gibi) uretimi tamamen durdurmamali:
    gunun uc videosunun uretilmemesi, hizin biraz kaymasindan pahali.
    """
    try:
        deger = float(ham.strip().replace(",", "."))
    except (TypeError, ValueError):
        return yedek
    # ElevenLabs araligi disina cikan deger istegi tumden reddettiriyor.
    return min(1.2, max(0.7, deger))


@dataclass(frozen=True)
class Ayarlar:
    site: str
    # Sitedeki cron uçlarının paylaşılan anahtarı (web tarafında CRON_SECRET).
    # Yalnızca satış ölçüsünü çekmek için kullanılıyor: içerik uçları herkese
    # açık, çünkü orada yayımlanmış metin var. Kaç rapor satıldığı yayımlanmış
    # bir bilgi değil, o yüzden o uç anahtar istiyor.
    site_gizli_anahtar: str
    # Uygulamanın mağaza adresi. Boşsa hiçbir video uygulamaya yönlendirmiyor
    # ve her şey eskisi gibi siteye gidiyor — yayında olmayan bir uygulamayı
    # anlatan video, izleyiciyi bulunmayan bir yere göndermek demek.
    uygulama: str
    instagram_kullanici_id: str
    instagram_jeton: str
    supabase_url: str
    supabase_anahtar: str
    supabase_kova: str
    seslendirme: str
    ses_hizi: str
    elevenlabs_hiz: float
    elevenlabs_anahtar: str
    elevenlabs_ses: str
    # Anlatıma noktalamayla duraksama eklensin mi. Açık olması doğru olan;
    # kapatma anahtarı, bir gün anlatımın hiç duraksamaması istenirse diye.
    #
    # Eskiden bu alan SSML etiketlerini açıp kapatıyordu. Etiket artık hiç
    # üretilmiyor: ElevenLabs onları SSML olarak işlemiyor, metin sanıp
    # okuyordu.
    duraklama: bool
    # Meta panelindeki Instagram uygulama kimliği ve gizli anahtarı.
    # Günlük çalışmada kullanılmıyorlar: jeton yenilemesi (`ig_refresh_token`)
    # yalnızca jetonun kendisiyle yapılıyor. Yalnızca yetkilendirmenin baştan
    # kurulması gerektiğinde — yeni bir izin eklendiğinde — lazım oluyorlar ve
    # o an elde olmaları, kurulumu tek komuta indiriyor. `.env` zaten gizli
    # dosya ve içinde bunlardan daha kritik olan jetonun kendisi duruyor.
    instagram_uygulama_id: str
    instagram_uygulama_sifresi: str
    # Jetonun en son ne zaman alındığı ya da yenilendiği (YYYY-AA-GG).
    # Instagram Login jetonu 60 gün yaşıyor ve yenilenmesi gerekiyor; bu tarih
    # olmadan "yenilenmeli mi" sorusunun cevabı yok ve her çalıştırmada
    # yenilemek Meta'nın "en az 24 saatlik olmalı" kuralına takılıyor.
    instagram_jeton_tarihi: str

    @property
    def instagram_hazir(self) -> bool:
        """Yayın yapılabilir mi. İkisi de olmadan Graph API'ye gidilemez."""
        return bool(self.instagram_kullanici_id and self.instagram_jeton)

    @property
    def depo_hazir(self) -> bool:
        """Instagram videoyu bir URL'den çekiyor; onu yayımlayacak yer var mı."""
        return bool(self.supabase_url and self.supabase_anahtar)


def ayarlari_oku() -> Ayarlar:
    return Ayarlar(
        site=os.environ.get("ASTROVA_SITE", "https://astro-va.com").rstrip("/"),
        site_gizli_anahtar=os.environ.get("ASTROVA_CRON_GIZLI", "").strip(),
        uygulama=os.environ.get("ASTROVA_UYGULAMA", "").strip(),
        instagram_kullanici_id=os.environ.get("IG_KULLANICI_ID", "").strip(),
        instagram_jeton=os.environ.get("IG_JETON", "").strip(),
        supabase_url=os.environ.get("SUPABASE_URL", "").strip().rstrip("/"),
        supabase_anahtar=os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip(),
        supabase_kova=os.environ.get("SUPABASE_KOVA", "sosyal").strip(),
        # tr-TR-EmelNeural: edge-tts'in Türkçe kadın sesi, ücretsiz ve kredi
        # harcamıyor. ElevenLabs karakter başına ücretli ve günde bir video
        # için farkı ödemeye değmiyor; anahtar girilirse yine de kullanılır.
        seslendirme=os.environ.get("SES", "tr-TR-EmelNeural"),
        # Anlatım hızı.
        #
        # Önceden +%8 idi ve "tutunmayı artırır" varsayımına dayanıyordu.
        # Yayınlanan videolarda ölçülen hız dakikada ~142 kelime çıktı:
        # Türkçe kelimeler uzun ve bu tempoda cümlenin sonu, başı
        # anlaşılmadan geliyor. Hedef kitle her yaştan; anlaşılmayan bir
        # cümle tutunma da getirmiyor, izleyici sadece kaydırıyor.
        #
        # Ölçüm: ElevenLabs 1.0 hızında 142 kelime/dakika. 0.88 çarpanı
        # ~125'e denk düşüyor — anlatan birinin temposu, haber spikeri
        # değil. edge-tts zaten daha yavaş okuduğu için yüzdesi daha
        # ölçülü: -%6'da video 39 saniyeye çıkıyordu ve o uzunlukta
        # tamamlanma oranı düşüyor.
        ses_hizi=os.environ.get("SES_HIZI", "-2%"),
        elevenlabs_anahtar=os.environ.get("ELEVENLABS_API_KEY", "").strip(),
        # Jessica: parlak ve sicak bir kadin sesi. Reels'te duz okuyan bir
        # anlatim dinlenmiyor; ELEVENLABS_SES ile degistirilebilir.
        elevenlabs_ses=os.environ.get("ELEVENLABS_SES", "cgSgspJ2msm6clMCkdW9").strip(),
        # ElevenLabs kendi hız çarpanını alıyor (0.7-1.2 arası). edge-tts'in
        # yüzdesiyle aynı işi yapıyor ama ayrı bir alan; ikisi ayrı ayrı
        # verilmezse hangi motor kullanılırsa kullanılsın tempo tutmuyor.
        elevenlabs_hiz=_ondalik(os.environ.get("ELEVENLABS_HIZ", "0.88"), 0.88),
        # Eski ad SSML= idi ve o adla yazılmış .env dosyaları hâlâ var;
        # ikisi de okunuyor, yenisi önce geliyor.
        duraklama=(os.environ.get("DURAKLAMA") or os.environ.get("SSML") or "1")
        .strip()
        .lower()
        not in {"0", "hayir", "hayır", "false"},
        instagram_uygulama_id=os.environ.get("IG_UYGULAMA_ID", "").strip(),
        instagram_uygulama_sifresi=os.environ.get("IG_UYGULAMA_SIFRESI", "").strip(),
        instagram_jeton_tarihi=os.environ.get("IG_JETON_TARIHI", "").strip(),
    )


def env_yaz(degerler: dict[str, str]) -> Path:
    """`.env` dosyasındaki anahtarları günceller, yoksa ekler.

    Hem kurulum (`jeton.py`) hem de günlük jeton yenilemesi buraya yazıyor:
    yenilenen jeton kalıcı olmazsa altmışıncı gün sistem sessizce duruyor.
    Var olan satırlar yerinde değiştiriliyor — dosyayı baştan yazmak
    kullanıcının eklediği yorumları siler.
    """
    yol = KOK / ".env"
    satirlar = yol.read_text(encoding="utf-8").splitlines() if yol.exists() else []
    yazildi = set()

    for i, satir in enumerate(satirlar):
        for anahtar, deger in degerler.items():
            if satir.startswith(f"{anahtar}="):
                satirlar[i] = f"{anahtar}={deger}"
                yazildi.add(anahtar)

    for anahtar, deger in degerler.items():
        if anahtar not in yazildi:
            satirlar.append(f"{anahtar}={deger}")

    yol.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    # Aynı süreç içinde yeniden okunduğunda eski değeri görmesin.
    os.environ.update(degerler)
    return yol
