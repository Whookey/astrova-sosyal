# Astrova Instagram

Her gün astro-va.com'un içeriğinden bir Reels üretip Instagram'a paylaşan
sistem. Amaç takipçi değil **trafik**: her video siteye bir sebeple gönderiyor
ve o sebep her formatta farklı.

```
kur.bat                  tek seferlik kurulum (sanal ortam + günlük görev)
calistir.bat             bugünün gönderisini üret ve paylaş
calistir.bat --yayinlama üret, paylaşma (çıktıyı gör)
calistir.bat --dogrula   anahtarlar çalışıyor mu, yayın izni var mı
calistir.bat --kaydir 2  günün ikinci gönderisi (akşam görevi bunu kullanıyor)
```

Kurulumdan sonra elle bir şey yapılmıyor: Windows Görev Zamanlayıcı her gün
10:00 ve 20:30'da çalıştırıyor.

## Ne üretiyor

Günde **iki** Reels: 10:00 ve 20:30. Format her seferinde değişiyor; sıra
siteden geliyor (`/api/social/today`), akşamki gönderi o sıradan iki
kaydırılmış formatı kullanıyor.

| Format | Hook | Nereye gönderiyor |
|---|---|---|
| `gunun_burclari` | "Bugün dört burcun günü tamamen değişiyor. Seninki var mı?" | `/horoscope` |
| `burc_uyumu` | "X ve Y uyumlu mu? Herkesin verdiği cevap yanlış." | `/iliski-raporu` |
| `yukselen` | "Güneş burcun sana hiç uymuyorsa, sorun sende değil." | `/yukselen-burc-hesaplama` |
| `tek_burc` | "X burcuysan bugünü kaydet." | ilgili burç sayfası |
| `dogum_haritasi` | "Güneş burcun, doğum haritanın sadece onda biri." | `/dogum-haritasi` |

Videolar 25-30 saniye. Kısa olması bilinçli: tamamlanma oranı Reels'in en ağır
sinyali ve otuz saniyede biten bir video kırk beşte bitenden çok daha fazla
kişiye gösteriliyor.

**Video nasıl görünüyor**

- Yazı sesin peşinden gidiyor: konuşulan kelime o anda altın rengiyle
  vurgulanıyor. Reels izleyicilerinin çoğu sesi kapalı başlatıyor ve senkron
  altyazı, sesi açmadan da videoyu takip edilebilir kılan tek şey.
- Öbekler noktalamaya göre bölünüyor, üçer kelime sayarak değil — cümlenin
  ortasından kesilen bir öbek yarım bir düşünce gibi duruyor ve okunmuyor.
- Arkada yavaş dönen bir burç çemberi, sürüklenen bir ışık ve kayan yıldızlar
  var. Kare hiçbir an tamamen durmuyor.
- Her video yorum sorusuyla bitiyor ("Senin burcun ne?"). Yorum, beğeniden de
  kaydetmeden de ağır bir sinyal ve astrolojide cevabı herkeste hazır.

**Metnin tamamı siteden geliyor, burada yeniden yazılmıyor.** Sebebi: paylaşımı
görüp siteye gelen kişi orada başka bir şey bulursa geri gelmiyor. Instagram'da
konuşan ile astro-va.com'da yazan aynı olmak zorunda.

## Kurulum

### 1. Sistemi kur

```
kur.bat
```

Sanal ortamı kurar, paketleri indirir, `.env` dosyasını oluşturur ve günlük
görevi kaydeder. Görev kaydı için **yönetici olarak** çalıştırmak gerekiyor;
çalıştırılmazsa her şey kurulur, yalnızca otomatik tetikleme olmaz.

`ffmpeg` gerekiyor. Yoksa: `winget install Gyan.FFmpeg`

Bu noktada sistem çalışır durumda: `calistir.bat --yayinlama` bugünün videosunu
`cikti/<tarih>/reel.mp4` olarak üretir. Paylaşmak için aşağıdaki adım gerekli.

### 2. Instagram bağlantısı

Bu, sistemdeki **tek insan işi** ve bir kez yapılıyor. Instagram'ın kendi
kuralı: hiçbir program kişisel bir hesaba paylaşım yapamaz.

Kullanılan yol **Instagram API with Instagram Login**. Facebook Sayfası
gerekmiyor: yetkilendirme doğrudan Instagram hesabıyla yapılıyor.

**a. Hesabı profesyonelleştir** (2 dakika, Instagram uygulamasında)

Ayarlar → Hesap türü ve araçlar → Profesyonel hesaba geç → **Yaratıcı** ya da
**İşletme**. Facebook Sayfası'na bağlaman gerekmiyor.

**b. Meta uygulaması aç** (5 dakika, [developers.facebook.com](https://developers.facebook.com/apps))

1. **Uygulama oluştur** → tür: **İşletme**
2. Ürünler listesinden **Instagram**'ı ekle → **API setup with Instagram
   login** (Instagram girişiyle API kurulumu)
3. Aynı sayfada **Yönlendirme URI'leri** alanına şunu ekle — sondaki eğik
   çizgi dahil, harfi harfine:
   ```
   https://astro-va.com/
   ```
4. Aynı sayfadaki **Instagram uygulama kimliği** ve **Instagram uygulama gizli
   anahtarı**'nı not al

> Bunlar Facebook uygulama kimliğiyle **aynı değil**. Facebook olanı
> kullanırsan `jeton.py` "Invalid platform app" diyor.

Graph API Explorer'a hiç girilmiyor: gereken izinler
(`instagram_business_basic`, `instagram_business_content_publish`) onay
adresinin içinde zaten yazılı.

**c. Bağla** (1 dakika)

```
venv\Scripts\python jeton.py --uygulama-id INSTAGRAM_UYGULAMA_KIMLIGI --uygulama-sifresi INSTAGRAM_GIZLI_ANAHTAR
```

Betik bir onay adresi yazdırıyor. Adresi tarayıcıda aç, Instagram hesabınla
izin ver; tarayıcı `https://astro-va.com/?code=AQB...` adresine dönüyor. Adres
çubuğundaki adresin **tamamını** kopyalayıp betiğe yapıştır — kodu ayıklamayı
kendisi yapıyor.

Doğrulamak için `calistir.bat --dogrula`: hesabın kullanıcı adını ve takipçi
sayısını yazdırırsa bağlantı tamam.

> Instagram Login jetonu 60 gün geçerli ve yenilenebiliyor. Sistem her
> çalıştığında jetonun yaşına bakıyor, yedi günden eskiyse yeniliyor ve `.env`
> dosyasına geri yazıyor — yani bu adım pratikte bir kez yapılıyor. Sistemi
> aylarca hiç çalıştırmazsan jeton ölür; o zaman aynı komut tekrar
> çalıştırılıyor.

## Video Instagram'a nasıl gidiyor

Instagram dosya yüklemesi kabul etmiyor: videoyu herkese açık bir adresten
kendisi indiriyor. Bu yüzden üretilen dosya önce Supabase'e yükleniyor
(sitenin zaten kullandığı hesap), adresi Instagram'a veriliyor, paylaşım
bittikten sonra dosya siliniyor.

`SUPABASE_URL` ve `SUPABASE_SERVICE_ROLE_KEY` kurulumda `astrova-web`ten
kopyalandı; değiştirmen gereken bir şey yok.

## Bir şey ters giderse

Sistem hiçbir aşamada sessizce durmuyor.

- **Instagram anahtarları yoksa** → video ve açıklama `cikti/<tarih>/` altında
  bekliyor. Telefondan yüklemek bir dakika sürüyor; `aciklama.txt` içindeki
  metni olduğu gibi yapıştır.
- **Paylaşım başarısız olduysa** → aynı klasörde `hata.txt` var ve sebebi
  yazıyor. Video da duruyor, elle yüklenebilir.
- **Ertesi gün tekrar** çalıştığında eski klasör silinip yeniden üretiliyor;
  aynı gün iki kez çalıştırmak ikinci bir paylaşım yapmaz çünkü Instagram
  tarafında aynı video ikinci kez yüklenir — bunu istemiyorsan `--yayinlama`
  ile çalıştır.

## Klasörler

```
calistir.py       tek giriş noktası
jeton.py          Instagram bağlantısını kuran yardımcı
sosyal/
  ayar.py         yapılandırma, palet, ölçüler
  icerik.py       siteden gelen metni sahnelere böler
  animasyon.py    kare kare animasyon: senkron altyazı, ışık, çember
  seslendirme.py  ElevenLabs (kelime zamanlamalı) / edge-tts
  kurgu.py        kareler + ses → mp4 (ffmpeg, boru üzerinden)
  depo.py         Supabase'e yükleme, herkese açık adres
  instagram.py    Instagram API ile Reels yayını ve jeton yenileme
  gunluk.py       uçtan uca akış
cikti/<tarih>-<format>/  reel.mp4, kapak.png, aciklama.txt, gonderi.json
```

## Maliyet

Seslendirme dışında sıfır: ffmpeg ücretsiz, Supabase depolama zaten var,
Instagram API ücretsiz.

Seslendirme ElevenLabs'ten geliyor ve karakter başına ücretleniyor. Bir video
yaklaşık 400 karakter, günde iki video ~800 — ayda **24.000 karakter
civarı**. Creator planının aylık hakkı bunun çok üstünde.

`ELEVENLABS_API_KEY` silinirse sistem edge-tts'e düşüyor: ücretsiz, kelime
zamanlamalarını da veriyor, yani altyazı senkronu bozulmuyor. Kaybedilen tek
şey anlatımın kaydedilmiş insan gibi duyulması — ve bir Reels'te farkı ilk üç
saniyede duyuluyor.
