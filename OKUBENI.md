# Astrova Instagram

Her gün astro-va.com'un içeriğinden bir Reels üretip Instagram'a paylaşan
sistem. Amaç takipçi değil **trafik**: her video siteye bir sebeple gönderiyor
ve o sebep her formatta farklı.

```
kur.bat                  tek seferlik kurulum (sanal ortam + günlük görev)
calistir.bat             bugünün gönderisini üret ve paylaş
calistir.bat --yayinlama üret, paylaşma (çıktıyı gör)
calistir.bat --dogrula   anahtarlar çalışıyor mu, hangi hesaba bağlı
```

Kurulumdan sonra elle bir şey yapılmıyor: Windows Görev Zamanlayıcı her gün
10:00'da çalıştırıyor.

## Ne üretiyor

Format her gün sırayla değişiyor; sıra siteden geliyor (`/api/social/today`),
yani aynı gün kaç kez çalıştırılırsa çalıştırılsın aynı gönderi çıkıyor.

| Format | Video ne diyor | Nereye gönderiyor |
|---|---|---|
| `gunun_burclari` | Altı burcun günlük yorumu, hızlı geçen | `/horoscope` |
| `burc_uyumu` | Günün burç çifti ve uyum puanı | `/iliski-raporu` |
| `yukselen` | "Güneş burcun seni anlatmıyorsa sebebi bu" | `/yukselen-burc-hesaplama` |
| `tek_burc` | Günün burcu, tek burca odaklı | ilgili burç sayfası |
| `dogum_haritasi` | Haritada ne var, neden güneş burcundan fazlası | `/dogum-haritasi` |

Dördü satın alma niyetine yakın sayfalara gönderiyor. `gunun_burclari` en çok
kaydedilen format ve erişimi o taşıyor; diğerleri o erişimi paraya çeviriyor.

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
  gorsel.py       sahne karelerini çizer (Pillow)
  seslendirme.py  edge-tts ile sahne sahne seslendirme
  kurgu.py        kareler + ses → mp4 (ffmpeg)
  depo.py         Supabase'e yükleme, herkese açık adres
  instagram.py    Instagram API ile Reels yayını ve jeton yenileme
  gunluk.py       uçtan uca akış
cikti/<tarih>/    reel.mp4, kapak.png, aciklama.txt, gonderi.json
```

## Maliyet

Sıfır. edge-tts ücretsiz, ffmpeg ücretsiz, Supabase depolama zaten var,
Instagram API ücretsiz. `ELEVENLABS_API_KEY` girilirse seslendirme oraya
kayar ve karakter başına ücretlenir — otuz saniyelik bir videoda kulakla
duyulan fark, ödenen ücrete değmiyor.
