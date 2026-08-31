# Astrova Instagram

Her gün astro-va.com'un içeriğinden **üç** Reels üretip Instagram'a paylaşan
sistem. Amaç takipçi değil **trafik**: her video siteye bir sebeple gönderiyor
ve o sebep her formatta farklı.

```
kur.bat                  tek seferlik kurulum (sanal ortam + günlük görevler)
calistir.bat             sıradaki gönderiyi üret ve paylaş
calistir.bat --hepsi     günün üç Reels'ini birden üret
calistir.bat --yayinlama üret, paylaşma (çıktıyı gör)
calistir.bat --dogrula   anahtarlar çalışıyor mu, yayın izni var mı
calistir.bat --kaydir 1  sırada bir kaydırılmış formatı üret
testler.py               ağa çıkmadan çalışan denetimler
```

Kurulumdan sonra elle bir şey yapılmıyor: Windows Görev Zamanlayıcı her gün
**10:00, 15:30 ve 21:00**'de çalıştırıyor. Üç görev birbirinden bağımsız —
biri düşerse diğer ikisi yine paylaşıyor.

## Ne üretiyor

Günde üç Reels, üçü farklı formatta ve farklı amaçla. Sıra siteden geliyor
(`/api/social/today`); günün üç paylaşımı o sıradan 0, 1 ve 3 kaydırılmış
formatları kullanıyor, yani aynı gün aynı format iki kez çıkmıyor.

| Format | Ne yapıyor | Nereye gönderiyor |
|---|---|---|
| `gunun_burclari` | Üç burcun bugünü, her biri kendi sembolüyle | `/horoscope` |
| `burc_uyumu` | İki burç, bir soru, bir puan, bir açıklama | `/iliski-raporu` |
| `yukselen` | "Güneş burcun sana uymuyorsa sorun sende değil" | `/yukselen-burc-hesaplama` |
| `tek_burc` | Günün burcuna odaklanan tek konu | ilgili burç sayfası |
| `dogum_haritasi` | Haritanın güneş burcundan ibaret olmadığı | `/dogum-haritasi` |

Videolar 28-36 saniye. Kısa olması bilinçli: tamamlanma oranı Reels'in en ağır
sinyali.

## Videonun kurgusu

Her video bir **hikâye iskeleti** üzerine kuruluyor, cümle listesi değil:

```
KANCA      merak ya da iddia — ilk üç saniye
MERAK      neden bakmaya devam etmeli
BİLGİ      asıl veri (siteden gelen)
AÇIKLAMA   o verinin ne demek olduğu
SONUÇ      izleyiciye dönen cümle
ÇAĞRI      tek ve net bir adım
```

Kancalar ve çağrılar varyantlı ve tarihe göre dönüyor: iki video aynı cümleyle
başlamıyor, aynı cümleyle bitmiyor.

**Kare üç şeride bölünmüş ve bu bölünme videonun tamamında sabit:**

- **Üst** — ilerleme çubuğu, marka, adres. "Daha ne kadar var" sorusunun
  cevabını göremeyen izleyici kaydırıyor.
- **Orta** — sahnenin görseli. Sahne türüne göre değişiyor: iki burç sembolü ve
  aralarındaki bağ, tek sembol ve yörüngeleri, on iki sembolün dizildiği dönen
  zodyak çarkı, dolan puan halkası, takımyıldız, enerji halkaları.
- **Alt** — altyazı, Instagram'ın güvenli alanının içinde (alttan 452 px,
  sağdan 176 px arayüzün).

**Burç sembolleri emoji değil**: her biri vektörden çizilen, neon ışıklı bir
işaret (`burc_simge.py`). Emoji her telefonda başka türlü görünüyor ve
büyütülünce markanın değil işletim sisteminin tasarımı oluyor.

**Altyazı kelime kelime değil, anlam öbeği olarak bölünüyor.** Bölme noktaları
noktalama, gerçek konuşma sessizliği ve uzunluk dengesinden hesaplanıyor;
bütün ihtimaller arasından en iyisi seçiliyor. Konuşulan kelime beyazdan neon
camgöbeğine dönüyor — sıçrama, büyüme, dönme yok.

## Tekrarın engellenmesi

Üç ayrı yerde:

1. **Video içinde** (`metin.TekrarSuzgeci`) — sitenin özeti ile ilk bölümü
   çoğu zaman aynı cümleyle bitiyor. Aynı şeyi iki kez söyleyen sahne bir
   sonraki kaynağa düşüyor, o da tekrarsa sahne hiç kurulmuyor. Sayı tekrarı
   ayrı ele alınıyor: aynı puanı iki kez duymak en çabuk fark edilen tekrar.
2. **Günler arası** (`hafiza.py`) — `reels/gecmis.json` son 60 günün
   konularını ve cümle köklerini tutuyor. Son 6 günde işlenmiş bir konu o gün
   atlanıyor, sıradaki format deneniyor.
3. **Yayın** — aynı gün aynı format iki kez paylaşılmıyor.

## Seslendirme

ElevenLabs (`eleven_multilingual_v2`) kelime kelime zamanlama döndürüyor ve
altyazı ona kilitleniyor. Metne gitmeden önce:

- **Normalizasyon** — kısaltmalar açılıyor, tırnak/tire biçimleri
  tekleştiriliyor, noktalama sonrası boşluk garanti altına alınıyor.
- **Duraksama** — dönüş kelimelerinden ("ama", "çünkü") önce gelen cümlenin
  sonuna üç nokta, vurgulanacak kelimenin öncesine virgül konuyor. Noktalama,
  hem ElevenLabs'te hem edge-tts'te duraksama üretiyor ve ekranda da doğru
  görünüyor.

**SSML etiketi gönderilmiyor** — bir süre gönderiliyordu ve sorun çıkardı.
ElevenLabs `<break time="0.18s" />` etiketini SSML olarak işlemiyor, metin
sanıp okuyor: ses "on sekiz saniye" diyordu. Dönen hizalamada `break`,
`time="0.18s"` ve `/>` parçaları kelime olarak geliyordu ve altyazı o
hizalamadan üretildiği için ekranda da görünüyorlardı. Hizalamada `<...>`
arasını atlayan eski çözüm işe yaramıyordu: ElevenLabs metni normalleştirirken
`<` işaretini düşürüyor ve atlama hiç tetiklenmiyor.

`ssml_temizle` ve altyazı süzgeci yerinde duruyor — etiket artık üretilmese de
sızan bir kırıntının bedeli gereksiz bir kontrolün bedelinden yüksek.

**Düşme sırası:** ElevenLabs bir sahnede hata verirse anlatımın **tamamı**
edge-tts ile baştan
üretiliyor (yarısı bir sesle yarısı başka sesle olan video paylaşılamaz).
`ELEVENLABS_API_KEY` hiç girilmezse doğrudan edge-tts kullanılıyor: ücretsiz
ve kelime zamanlaması veriyor, kaybedilen tek şey anlatımın insan gibi
duyulması.

## Kalite denetimi

Video yayına gitmeden önce dosyaya bakılıyor (`kalite.py`): çözünürlük, kare
hızı, kodek, ses akışı, ses tepe seviyesi (kırpılma), sessizlik, süre,
tamamen siyah bölüm ve örneklenen karelerin gerçekten dolu olması. Denetim
geçmezse **yayın yapılmıyor** — bozuk bir videoyu paylaşmak, o gün hiç
paylaşmamaktan kötü. Sebep klasördeki `hata.txt` ve `log.jsonl` dosyalarında.

## Kurulum

### 1. Sistemi kur

```
kur.bat
```

Sanal ortamı kurar, paketleri indirir, `.env` dosyasını oluşturur ve üç günlük
görevi kaydeder. Görev kaydı için **yönetici olarak** çalıştırmak gerekiyor;
çalıştırılmazsa her şey kurulur, yalnızca otomatik tetikleme olmaz.

`ffmpeg` gerekiyor. Yoksa: `winget install Gyan.FFmpeg`

Bu noktada sistem çalışır durumda: `calistir.bat --yayinlama --hepsi` günün üç
videosunu `reels/<tarih>/` altına üretir.

### 2. Instagram bağlantısı

Bu, sistemdeki **tek insan işi** ve bir kez yapılıyor. Instagram'ın kendi
kuralı: hiçbir program kişisel bir hesaba paylaşım yapamaz.

Kullanılan yol **Instagram API with Instagram Login**. Facebook Sayfası
gerekmiyor.

**a. Hesabı profesyonelleştir** (2 dakika, Instagram uygulamasında)

Ayarlar → Hesap türü ve araçlar → Profesyonel hesaba geç → **Yaratıcı** ya da
**İşletme**.

**b. Meta uygulaması aç** (5 dakika, [developers.facebook.com](https://developers.facebook.com/apps))

1. **Uygulama oluştur** → tür: **İşletme**
2. Ürünler listesinden **Instagram** → **API setup with Instagram login**
3. **Yönlendirme URI'leri** alanına, sondaki eğik çizgi dahil:
   ```
   https://astro-va.com/
   ```
4. **Instagram uygulama kimliği** ve **gizli anahtarı**'nı not al

> Bunlar Facebook uygulama kimliğiyle **aynı değil**. Facebook olanı
> kullanırsan `jeton.py` "Invalid platform app" diyor.

**c. Bağla** (1 dakika)

```
venv\Scripts\python jeton.py --uygulama-id INSTAGRAM_UYGULAMA_KIMLIGI --uygulama-sifresi INSTAGRAM_GIZLI_ANAHTAR
```

Betik bir onay adresi yazdırıyor. Adresi tarayıcıda aç, izin ver; tarayıcı
`https://astro-va.com/?code=AQB...` adresine dönüyor. Adres çubuğundaki adresin
**tamamını** kopyalayıp betiğe yapıştır.

Doğrulamak için `calistir.bat --dogrula`.

> Jeton 60 gün geçerli. Sistem her çalıştığında yaşına bakıp gerekiyorsa
> yeniliyor ve `.env` dosyasına geri yazıyor.

## Video Instagram'a nasıl gidiyor

Instagram dosya yüklemesi kabul etmiyor: videoyu herkese açık bir adresten
kendisi indiriyor. Üretilen dosya önce Supabase'e yükleniyor, adresi
Instagram'a veriliyor, paylaşım bittikten sonra hem video hem kapak siliniyor.

## Bir şey ters giderse

Sistem hiçbir aşamada sessizce durmuyor.

- **Instagram anahtarları yoksa** → video ve açıklama `reels/<tarih>/reel-NN/`
  altında bekliyor. Telefondan yüklemek bir dakika sürüyor; `aciklama.txt`
  içindeki metni olduğu gibi yapıştır.
- **Bir adım başarısız olduysa** → aynı klasörde `log.jsonl` hangi adıma kadar
  gelindiğini, `hata.txt` sebebini yazıyor.
- **Üç videodan biri düştüyse** → diğer ikisi yine paylaşıldı.

## Klasörler

```
calistir.py       tek giriş noktası
jeton.py          Instagram bağlantısını kuran yardımcı
testler.py        ağa çıkmadan çalışan denetimler
sosyal/
  ayar.py         yapılandırma, palet, ölçüler
  icerik.py       senaryo motoru: hikâye iskeleti, kancalar, çağrılar
  metin.py        tekrar süzgeci, TTS normalizasyonu, duraksama, senaryo denetimi
  altyazi.py      cümleyi anlam öbeklerine bölme (dinamik programlama)
  burc_simge.py   on iki burç sembolü, vektörden çizilen
  arkaplan.py     koyu neon uzay, paralaks katmanlar
  sahne_gorsel.py sahne başına görsel kurulum
  animasyon.py    kare kare kurgu, kinetik tipografi, SRT
  cizim.py        ortak çizim yardımcıları
  seslendirme.py  ElevenLabs / edge-tts, kelime zamanlaması
  kurgu.py        kareler + ses → mp4 (ffmpeg, boru üzerinden)
  kalite.py       render sonrası QA
  hafiza.py       içerik hafızası, günler arası tekrar
  depo.py         Supabase'e yükleme
  instagram.py    Instagram API ile Reels yayını ve jeton yenileme
  gunluk.py       uçtan uca akış, günün üçlüsü
reels/<tarih>/reel-NN/
  senaryo.json  final.mp4  kapak.png  altyazi.srt
  aciklama.txt  etiketler.txt  metadata.json  log.jsonl  ses/
reels/gecmis.json  içerik hafızası
```

## Maliyet

Seslendirme dışında sıfır. ElevenLabs karakter başına ücretli: bir video
yaklaşık 450 karakter, günde üç video ~1350 — ayda **40.000 karakter
civarı**. Creator planının aylık hakkı bunun üstünde.
