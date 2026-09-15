# Astrova Instagram

Her gün astro-va.com'un içeriğinden **üç** Reels üretip Instagram'a paylaşan,
sonucunu ölçen ve ölçtüğünden öğrenen sistem. Amaç takipçi değil **trafik ve
kullanım**: her video siteye bir sebeple gönderiyor, o sebep her formatta
farklı ve hangi sebebin işe yaradığı kaydediliyor.

```
kur.bat                  tek seferlik kurulum (sanal ortam + günlük görevler)
calistir.bat             günün sıradaki slotunu üret ve paylaş
calistir.bat --hepsi     günün üç Reels'ini birden üret
calistir.bat --telafi 2  slota kadar (dâhil) paylaşılmamışı tamamla
calistir.bat --yayinlama üret, paylaşma (çıktıyı gör)
calistir.bat --dogrula   anahtarlar çalışıyor mu, yayın izni var mı
calistir.bat --plan      bugün ne üretilecek ve neden
calistir.bat --performans yayımlananların ölçülerini topla
calistir.bat --yorumlar  yorumlardan konu fırsatı çıkar
calistir.bat --rapor     sistemin şimdiye kadar öğrendikleri
calistir.bat --site-olculeri indirilen.csv   GA4 çıktısını deftere al
calistir.bat --satislar  siteden satış sayılarını çek
testler.py               ağa çıkmadan çalışan denetimler
```

Kurulumdan sonra elle bir şey yapılmıyor: Windows Görev Zamanlayıcı her gün
**10:00, 15:30, 21:00 ve 23:45**'te çalıştırıyor. Dördü birbirinden bağımsız —
biri düşerse kalanlar yine paylaşıyor. 15:30'dan sonraki üç görev `--telafi`
kullanıyor: kendi slotuna geçmeden önce o saate kadarki slotlardan hâlâ
paylaşılmamış olanı da tamamlıyor — bilgisayar 10:00'da kapalıysa sabah slotu
kaybolmuyor, öğleden sonra ya da akşam ikisi birden çıkıyor. 23:45'teki dördüncü
görev son bir denemedir: günün hiçbir saati isabet etmediyse bile gün bitmeden
bir şans daha var. Görevler ayrıca **uykudaki bilgisayarı uyandırıp çalışıyor**
ve bilgisayar o saatte kapalıysa **açılır açılmaz kaçırılanı yakalıyor**
(`kur.bat`'ın kaydettiği Görev Zamanlayıcı ayarları) — "günde üç video" artık
bilgisayarın o üç dakikada açık olmasına bağlı değil.

## Günün planı

Üç görev birbirini görmüyor. Bu yüzden hangi slotta ne üretileceğine gün
başında bir kez karar veriliyor ve karar `reels/<tarih>/plan.json` dosyasına
yazılıyor; üç süreç de aynı dosyayı okuyor.

Plan üç şeye bakıyor:

- **Denge** — günün üç videosu üç ayrı **amaç öbeğinden**: keşif (erişim,
  paylaşım), topluluk (etkileşim, kaydetme), ürün (trafik, dönüşüm). Üçü de
  erişim olursa hesap büyür ama kimse siteye gelmez; üçü de dönüşüm olursa
  hesap reklam panosuna döner. Öbek sırası sabit değil, son yayımlananlara
  bakıyor.
- **Performans** — öbeğin içinden format, kanca türü, uzunluk ve açıklama
  varyantı deney motoruna soruluyor. Her kararın sebebi plana ve `log.jsonl`e
  yazılıyor: *"kazanan: 'kacirma' 7 örnekte platform skoru 0.42"*.
- **Tekrar** — son 6 günde işlenmiş konu, son 2 günde kullanılmış format ve
  son 3 haftada kullanılmış kanca eleniyor.

**Yalnızca bugünün planı diske yazılıyor.** `--gun` ile başka bir tarih
denenince (örn. `--plan --gun 2026-09-20`) plan yine hesaplanıyor ama
kalıcı olmuyor — önizleme. Bunun sebebi yaşanmış bir hata: birkaç gelecek
tarih elle denenmiş ve o anki (henüz ölçüm birikmemiş) performans
defteriyle hesaplanan planlar gerçek günlerin dosyasına yazılmış. O
tarihler geldiğinde sistem "bugünün planı" diye o dosyayı okudu ve beş gün
boyunca her slot, hafta önce dondurulmuş bir karara göre "hiç denenmemiş"
diye keşif moduna düştü — o günlere kadar biriken gerçek ölçüm plana hiç
giremedi.

`--kaydir` artık formatı değil **slotu** seçiyor (0 → 1. slot, 1 → 2., 3 →
3.); ne üretileceğine plan karar veriyor. `--format` ile elle üretim planı hiç
okumuyor.

## Ne üretiyor

**Altı format plana giriyor** (`icerik.ROTASYON`), her biri kendi amacı ve
kendi hedef sayfasıyla:

| Format | Ne yapıyor | Nereye gönderiyor | Amaç | Medyan izlenme |
|---|---|---|---|---|
| `tek_burc` | Günün burcuna odaklanan tek konu | ilgili burç sayfası | erişim | 1982 |
| `burc_uyumu` | İki burç, bir puan, puanın neyi ölçmediği | çiftin uyum sayfası | etkileşim | 1940 |
| `iliski_dinamigi` | Puan değil, ilişkinin içindeki tek bir dinamik | `/iliski-raporu` | dönüşüm | 1594 |
| `element_karsilastirma` | İki burç, iki element, aynı şeyi farklı hızda istemek | çiftin uyum sayfası | paylaşım | 1562 |
| `mini_test` | Üç madde, izleyici sayıyor | `/yukselen-burc-hesaplama` | etkileşim | 1201 |
| `gunun_burclari` | Üç burcun bugünü, her biri kendi sembolüyle | `/horoscope` | erişim | 1011 |

### Emekli edilen üç format

Kodları duruyor ve `--format` ile elle hâlâ üretilebiliyorlar; plana
girmiyorlar.

| Format | Nereye gönderiyordu | Medyan izlenme |
|---|---|---|
| `mit_vs_gercek` | mite göre değişiyor | 232 |
| `yukselen` | `/yukselen-burc-hesaplama` | 206 |
| `dogum_haritasi` | `/dogum-haritasi` | 191 |

31 ölçülmüş video üzerinde iki küme hiç çakışmıyor: kalanların en kötüsü,
emekli edilenlerin en iyisinin dört katı. Ayrım formatın adında değil,
konusunun **kime ait olduğunda**: kalan altısı hep birine ait bir şey
anlatıyor (bir burcun günü, bir çiftin uyumu), emekli üçü astrolojinin
kendisini anlatıyor ("yükselen nedir", "doğum haritası nedir"). İzleyici
kendini aramaya geliyor, ders dinlemeye değil.

Aynı ayrım kanca bankasında da görünüyor: kalan altı formatın kancalarının
neredeyse tamamı somut (cümlesinde bir burç adı geçiyor), emekli üçünün
çoğu soyut — `mit_vs_gercek` yedi kancasının yalnızca ikisi somut.

**Ürünün anlatılmasından vazgeçilmedi, anlatıldığı yer değişti.** Emekli üç
format ücretsiz hesaplayıcı sayfalarına trafik taşıyordu ve medyan 200
izlenmeyle taşıyordu. O iş artık izlenen formatların indiği sayfalarda
duruyor: sitedeki her içerik sayfasının ilk ekranında ücretsiz hesaplayıcıya
çıkan tek bir düğme var (`components/public/hizli-baslangic.tsx`). 1982
izlenen bir videonun indiği sayfadaki düğme, 191 izlenen bir videodan daha
çok kişiye görünüyor.

Buraya bir format geri eklenecekse ölçüyle eklenmeli: `--format` ile birkaç
kez üretilip `--performans` defterine girdikten sonra.

Videolar 22-38 saniye. Uzunluk sabit değil: plan "kısa / orta / uzun"
kademelerinden birini seçiyor ve hangisinin daha iyi tuttuğu ölçülüyor.

**Sitede olmayan hiçbir astrolojik iddia üretilmiyor.** Bütün veri
`/api/social/today` uçundan geliyor; burada yeniden yazılan tek şey o bilgiyi
saran cümleler. Formatlar veriye bağlı: `mini_test` sitenin karakter özetini
üç maddeye bölemezse o format o gün hiç planlanmıyor.

## Videonun kurgusu

Her video bir **hikâye iskeleti** üzerine kuruluyor, cümle listesi değil:

```
KANCA      merak ya da iddia — ilk üç saniye
MERAK      neden bakmaya devam etmeli
SÖZ        bu videonun vereceği şey (kancanın karşılığı)
BİLGİ      asıl veri (siteden gelen)
DÖNÜŞ      beklenmeyen taraf — videonun döndüğü yer
SONUÇ      izleyicinin kendisiyle kurduğu bağ
ÇAĞRI      tek ve net bir adım
```

İskelet **esnek**: uzunluk kademesine göre yalnızca süre dolduran vuruş
düşüyor (önce SÖZ, sonra AÇIKLAMA, sonra MERAK). Kanca, bilgi, dönüş ve çağrı
hiç düşmüyor.

### Kanca

Kanca artık rastgele bir cümle değil, bir **tür**: merak, çelişki, şaşırtan
bilgi, soru, karşılaştırma, tanıdık sorun, kaçırma, test, gerilim, kişisel
ilgi. Format başına beş ile yedi kanca var ve her birinin yanında **videonun o
kancaya karşılık vermek zorunda olduğu söz** yazılı (`kanca.py`). İkisi aynı
yerde durduğu için ayrılamıyorlar — karşılığı olmayan kanca tık tuzağıdır.

Yasaklı kalıplar: "bugün size", "biliyor muydunuz", "astrolojiye göre", "bu
videoda"… Denetim bunları yakalıyor. Son üç haftada kullanılmış bir kanca
yeniden seçilmiyor.

**Somutluk kuralı.** İlk sekiz videonun ölçüsü tek bir ayrım gösterdi:
kancasında bir burç adı geçen dört video 1035–5082 izlenme aldı, geçmeyen
dört video 123–498'de kaldı. İki küme hiç çakışmıyor; ortalama izlenme
süresi 8.9 saniyeye karşı 3.2 saniye. Aynı veride kanca **kategorisi**
hiçbir ayrım üretmedi.

Bu yüzden seçim sırası şu: taze somut → taze soyut → eski somut. Somut
kanca, cümlesinde doldurulacak bir alan taşıyan kanca ("{ad} burcunun üç
temel özelliğinden kaçı sende var?"); soyut olan taşımayan ("Astroloji
hakkında en çok tekrar edilen cümle yanlış."). Somutluk tekrar yasağını
ezmiyor — bir kancayı üç hafta içinde ikinci kez kullanmaktansa soyut ama
duyulmamış olan seçiliyor.

Burca bağlı olmayan formatlar (yükselen, doğum haritası, mit/gerçek, günün
burçları) da artık günün odak burcunu kancaya alıyor. Burç adı konunun değil
**muhatabın** adı: anlatılan şey herkes için aynı ve kanca da bunu vaat
ediyor. Günün burçlarında adı geçen burç, anlatılan üç burcun ilki olacak
şekilde sıraya alınıyor — adı geçip anlatılmayan burç tık tuzağı olurdu.

### Çağrı

Videonun sonunda **tek** bir istek duyuluyor ve o istek videonun konusunun
doğal devamı. Yükselen anlatıldıysa yükselen hesaplamak, uyum anlatıldıysa o
çiftin sayfasına bakmak. Hangi eylemin isteneceği videonun amacına bakıyor:
etkileşim videosu yorum, kaydetme videosu kaydetmeyi, trafik videosu siteyi
istiyor. İkisi aynı anda istenmiyor — iki şey duyan izleyici ikisini de
yapmıyor.

Videoda yalnızca alan adı (`astro-va.com`) konuşuluyor; tam yol 80 puntoda
ekrana sığmıyor. Yol açıklamada duruyor.

### Açıklama

Açıklama videonun yazılı kopyası değil, devamı: videoda söylenmeyen bağlam,
ürünün neden işe yaradığı ve **ikinci** bir eylem. Videoda yorum istendiyse
açıklamada kaydetme isteniyor, videoda siteye gönderildiyse açıklamada yorum.
İlk satırın üç varyantı var (bağlam / merak / fayda) ve hangisinin daha çok
"devamı"na bastırdığı ölçülüyor.

Videoda geçen bir paragraf açıklamadan otomatik düşüyor — tekrar süzgeci
açıklamaya da bakıyor.

### Ekran

**Kare üç şeride bölünmüş ve bu bölünme videonun tamamında sabit:**

- **Üst** — ilerleme çubuğu, marka, adres.
- **Orta** — sahnenin görseli: iki burç sembolü, tek sembol ve yörüngeleri,
  dönen zodyak çarkı, dolan puan halkası, takımyıldız, element üçgeni, enerji
  halkaları.
- **Alt** — altyazı, Instagram'ın güvenli alanının içinde (alttan 452 px,
  sağdan 176 px arayüzün).

**Burç sembolleri emoji değil**: her biri vektörden çizilen, neon ışıklı bir
işaret (`burc_simge.py`).

**Altyazı kelime kelime değil, anlam öbeği olarak bölünüyor.** Konuşulan
kelime beyazdan neon camgöbeğine dönüyor — sıçrama, büyüme, dönme yok.

## Ölçüm ve kimlik

Her videonun sabit bir kimliği var: `ig_20260901_s02` — tarih ve slottan
türüyor, yeniden üretilse de değişmiyor. Kimlik `metadata.json`,
`senaryo.json`, `reels/gecmis.json` ve `reels/kimlikler.jsonl` dosyalarına
yazılıyor ve şunları taşıyor:

```
content_id  date  slot  format  topic  intent  destination  destination_url
tracked_url  hook_variant  hook_category  cta_variant  caption_variant
visual_variant  length_bucket  experiment_id  campaign  platform  source
medium  duration_s  media_id
```

`tracked_url` hedefin UTM'li hâli:

```
https://astro-va.com/yukselen-burc-hesaplama
  ?utm_source=instagram&utm_medium=reels&utm_campaign=astrova_reels
  &utm_content=ig_20260901_s02&utm_term=yukselen
```

`utm_content` doğrudan içerik kimliği; sitede GA4 kurulu ve `utm_*`
parametrelerini kendiliğinden okuyor, yani ölçüm için siteye yeni bir sistem
kurulmuyor.

**Bilinmesi gereken sınır:** Instagram'da açıklamadaki bağlantı tıklanabilir
değil ve profildeki bağlantıyı API ile değiştirmek mümkün değil. Dolayısıyla
UTM'li adres videonun içinde kullanılmıyor; profildeki bağlantıya konduğunda
ya da bir gönderi öne çıkarıldığında ölçüm oradan yürüyor. Tıklanabilir
bağlantı olmadan kurulabilen zincir şu: **her format ayrı bir sayfaya
gönderiyor** ve GA4'ün açılış sayfası raporu hangi formatın trafik getirdiğini
yolun kendisinden söylüyor.

## Öğrenme halkası

```
üretim → yayın → ölçüm → özet → plan → üretim
```

- **Ölçüm** (`--performans`) — yayımlanan her Reel'in izlenme, erişim,
  kaydetme, paylaşma, yorum ve ortalama izlenme süresi resmi ölçüm ucundan
  çekiliyor (`GET /{media-id}/insights`) ve `reels/performans.json` dosyasına
  yazılıyor. Otuz günden eski videolar sorulmuyor, aynı gün ikinci kez
  sorulmuyor. **Günün her görevi bunu kendiliğinden yapıyor** — önceden
  yalnızca `--hepsi` çağırıyordu ve günlük görevlerin hiçbiri `--hepsi`
  geçmediği için defter günlerce güncellenmedi: plan "kazanan" diye bir şey
  göremedi, her slot "hiç denenmemiş" diye keşif moduna düştü ve birikmiş
  gerçek ölçüm hiç karara giremedi. Artık 10:00'dan başlayarak her görev
  önce ölçümü güncelliyor, sonra üretiyor.
- **Skor** — ham izlenme karşılaştırma için işe yaramıyor (hesap büyüdükçe her
  video daha çok izleniyor). Ölçülen şey erişime oranla ne yapıldığı;
  paylaşma ve kaydetme beğeniden ağır. Buna tutulma ekleniyor: ortalama
  izlenme süresinin videonun kendi süresine oranı. Süre kimlikte yoksa
  üretim klasöründeki `metadata.json` dosyasından kurtarılıyor, o da yoksa
  `VARSAYILAN_SURE` kullanılıyor — terimi sıfır bırakmak, kimlik katmanından
  önce yayımlanmış videoları ne yaparlarsa yapsınlar sıralamanın sonuna
  atıyordu ve hesabın en çok izlenen videosu tam bu yüzden dördüncü sıradaydı.
- **İş ölçüsü** — Instagram siteye ne olduğunu bilmiyor, GA4 biliyor. GA4'te
  `utm_content` kırılımlı bir rapor açıp CSV indir ve:
  ```
  calistir.bat --site-olculeri "C:\Users\...\Downloads\rapor.csv"
  ```
  Sütun adları aranmıyor, **değerlerden** bulunuyor: hangi sütunda
  `ig_YYYYAAGG_sNN` biçiminde değerler varsa kimlik sütunu odur. Arayüz dili
  Türkçe de olabilir İngilizce de; oturum, kullanıcı, hesaplama ve satın alma
  sütunları başlıktan tanınıyor ve hangilerinin tanındığı ekrana yazılıyor.
  Her aktarım öncekinin üstüne ekleniyor, silmiyor.

  Sonuç `reels/site-olculeri.json` dosyasında; elle de yazılabilir:
  ```json
  {"ig_20260901_s02": {"oturum": 120, "hesaplama": 14, "satis": 1}}
  ```
  Veri geldiği anda iş skoru **platform skorunun önüne geçiyor**. Dosya yoksa
  sistem yalnızca platform tarafından öğreniyor ve raporda bunu açıkça
  söylüyor.
- **Satış** (`--satislar`) — GA4'ün göremediği tek sayı. Ödeme Shopier'in alan
  adında yapılıyor ve alıcı siteye oradan dönüyor; GA4 için bu, yönlendireni
  `shopier.com` olan **yeni bir oturum**. Satın alma, onu getiren videoyla aynı
  oturumda olmadığı için kampanyaya hiç yazılmıyor — yani iş skorunun en ağır
  terimi (`satis * 20`) CSV'den hiçbir zaman gelmiyor.

  Site tarafında içerik kimliği siparişin kendi satırında duruyor, o yüzden bu
  kopuş orada önemsiz:
  ```
  calistir.bat --satislar
  ```
  Sayıyı `/api/social/atif` ucundan alıp GA4'ten gelen oturum ve hesaplama
  sayılarının yanına yazıyor; var olan alanları silmiyor. İki şey gerekiyor:
  `.env` içinde `ASTROVA_CRON_GIZLI` (sitedeki `CRON_SECRET` ile aynı değer) ve
  sitede `20260901_siparis_atif.sql` migration'ının çalışmış olması.
- **Deney** (`deney.py`) — üç kural: denenmemiş varyant önce denenir; üç
  örnekten az veriyle kazanan ilan edilmez; her üç seçimden biri kasıtlı
  keşiftir. Rastgelelik yok, seçim tarihten türüyor.
- **Rapor** (`--rapor`) — format, kanca türü, çağrı, açıklama, hedef, uzunluk,
  amaç ve kapak görseli boyutlarında hangi değerin ne getirdiği. Karşılaştırma
  her zaman **aynı amaçtaki** videolar arasında: yüksek izlenme + düşük tıklama
  bir başarısızlık değil, farklı bir başarı.

## Yorumlar

`--yorumlar` kendi gönderilerimizin yorumlarını resmi uçtan okuyor
(`GET /{media-id}/comments`) ve tekrar eden soruları sayıyor. Kazıma yok,
tarayıcı otomasyonu yok. Yorumun metni, kim yazdığı hiçbir yere yazılmıyor —
saklanan şey yalnızca "ilişki konulu soru kaç kez geldi" ve "hangi ikili kaç
kez soruldu". Bir tema üç kereyi geçtiyse o günün aday format listesi ona
daralıyor ve sebebi plana yazılıyor.

Sistem okuyor, konuşmuyor: yoruma cevap yazılmıyor, yorum silinmiyor.

## Tekrarın engellenmesi

Dört ayrı yerde:

1. **Video içinde** (`metin.TekrarSuzgeci`) — aynı şeyi iki kez söyleyen sahne
   bir sonraki kaynağa düşüyor. Sayı tekrarı ayrı ele alınıyor. Kapanış
   çağrısı bu kuralın dışında: konunun kelimelerini yeniden kullanması doğru
   olan.
2. **Açıklamada** — videoda söylenmiş bir paragraf açıklamaya girmiyor.
3. **Günler arası** (`hafiza.py`) — `reels/gecmis.json` son 60 günün
   konularını, cümle köklerini ve kullanılmış varyantlarını tutuyor. Son 6
   günde işlenmiş konu, son 3 haftada kullanılmış kanca ve çağrı atlanıyor.
4. **Yayın** — aynı gün aynı format iki kez paylaşılmıyor.

## Seslendirme

ElevenLabs (`eleven_multilingual_v2`) kelime kelime zamanlama döndürüyor ve
altyazı ona kilitleniyor. Metne gitmeden önce:

- **Normalizasyon** — kısaltmalar açılıyor, tırnak/tire biçimleri
  tekleştiriliyor, noktalama sonrası boşluk garanti altına alınıyor.
- **Duraksama** — dönüş kelimelerinden ("ama", "çünkü") önce gelen cümlenin
  sonuna üç nokta, vurgulanacak kelimenin öncesine virgül konuyor.

**SSML etiketi gönderilmiyor** — bir süre gönderiliyordu ve sorun çıkardı.
ElevenLabs `<break time="0.18s" />` etiketini SSML olarak işlemiyor, metin
sanıp okuyor: ses "on sekiz saniye" diyordu. `ssml_temizle` ve altyazı süzgeci
yerinde duruyor — etiket artık üretilmese de sızan bir kırıntının bedeli
gereksiz bir kontrolün bedelinden yüksek.

**Düşme sırası:** ElevenLabs bir sahnede hata verirse anlatımın **tamamı**
edge-tts ile baştan üretiliyor (yarısı bir sesle yarısı başka sesle olan video
paylaşılamaz). `ELEVENLABS_API_KEY` hiç girilmezse doğrudan edge-tts
kullanılıyor.

## Kalite denetimi

Üç aşamada, hepsi yayından önce:

1. **Senaryo** (`metin.senaryo_kontrol`, `kalite.senaryo_denetle`) — boş
   sahne, çok uzun cümle, tık tuzağı, videonun içinde tekrar, kanca ilk sahnede
   mi, çağrı tek ve son sahnede mi, kanca yorulmuş bir kalıpla mı başlıyor,
   görsel çeşitliliği yeterli mi, açıklamada adres var mı, etiket sayısı makul
   mü.
2. **Kurgu** (`kalite.kurgu_denetle`) — render'dan **önce**: altyazı güvenli
   alanın içinde mi, satır sayısı üçü geçiyor mu, yazı kenara taşıyor mu, ses
   ile altyazı zamanları uyuşuyor mu, sahne içinde uzun sessizlik var mı, kanca
   ilk altı saniyede bitiyor mu, çağrı videonun son %40'ında başlıyor mu.
   Taşan bir altyazıyı render'dan sonra bulmak, o süreyi iki kez harcamak.
3. **Dosya** (`kalite.denetle`) — çözünürlük, kare hızı, kodek, ses akışı, ses
   tepe seviyesi, sessizlik, süre, tamamen siyah bölüm ve örneklenen karelerin
   dolu olması.

Herhangi biri geçmezse **yayın yapılmıyor** — bozuk bir videoyu paylaşmak, o
gün hiç paylaşmamaktan kötü. Sebep klasördeki `hata.txt` ve `log.jsonl`
dosyalarında.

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

**İstenen izinler dört tane:**

| İzin | Ne için | Olmazsa |
|---|---|---|
| `instagram_business_basic` | hesabı okumak | hiçbir şey çalışmaz |
| `instagram_business_content_publish` | Reels yayınlamak | yayın yapılamaz |
| `instagram_business_manage_insights` | izlenme/kaydetme ölçüleri | sistem öğrenmez |
| `instagram_business_manage_comments` | kendi yorumlarımızı okumak | konu fırsatı çıkmaz |

Son ikisi yayın için gerekli değil; yoksa sistem paylaşmaya devam ediyor,
yalnızca öğrenme kapalı kalıyor.

**İzin listesi değiştiğinde jetonun yeniden üretilmesi gerekiyor** — Meta
panelinde izni eklemek eldeki jetona kapsam eklemiyor. Uygulama kimliği ve
gizli anahtarı `.env` içinde durduğu için (`IG_UYGULAMA_ID`,
`IG_UYGULAMA_SIFRESI`; `jeton.py` ilk başarılı bağlantıda kendisi yazıyor)
yeniden yetkilendirme bayraksız çalışıyor:

```
venv\Scripts\python jeton.py
```

Adres tarayıcıda açılıp onaylanıyor, dönen adres yapıştırılıyor. Kontrol:
`calistir.bat --dogrula` — ölçüm satırı artık video sayısı yazıyorsa izin
geçmiş demektir.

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
- **Üç videodan biri düştüyse** → plandaki yedek formatlar sırayla deneniyor;
  o da olmazsa diğer ikisi yine paylaşıldı.
- **Bir görevin saati hiç çalışmadıysa** (bilgisayar kapalı/uykuda) → bir
  sonraki görev `--telafi` ile o slotu da yakalıyor; 23:45'teki görev son bir
  deneme. Hiçbiri çalışmadıysa (bilgisayar o gün hiç açılmadıysa) gün
  telafi edilmiyor — elle `calistir.bat --telafi 3` çalıştırılabilir.
- **Ölçüm alınamıyorsa** → `--dogrula` izin eksikse söylüyor.

## Klasörler

```
calistir.py       tek giriş noktası
jeton.py          Instagram bağlantısını kuran yardımcı
testler.py        ağa çıkmadan çalışan denetimler (551 denetim)
sosyal/
  ayar.py         yapılandırma, palet, ölçüler
  plan.py         günün planı: slot, format, amaç, varyant
  icerik.py       senaryo motoru: hikâye iskeleti, dokuz format, açıklama
  kanca.py        kanca bankası: tür, cümle ve verilen söz
  cagri.py        çağrı motoru: amaca ve hedefe bağlı tek eylem
  kimlik.py       içerik kimliği, hedef seçimi, UTM
  deney.py        varyant seçimi: keşif / kazanan, sebebiyle
  performans.py   ölçüm defteri ve varyant özetleri
  yorumlar.py     yorumlardan konu fırsatı
  metin.py        tekrar süzgeci, TTS normalizasyonu, senaryo denetimi
  altyazi.py      cümleyi anlam öbeklerine bölme (dinamik programlama)
  burc_simge.py   on iki burç sembolü, vektörden çizilen
  arkaplan.py     koyu neon uzay, paralaks katmanlar
  sahne_gorsel.py sahne başına görsel kurulum
  animasyon.py    kare kare kurgu, kinetik tipografi, SRT
  cizim.py        ortak çizim yardımcıları
  seslendirme.py  ElevenLabs / edge-tts, kelime zamanlaması
  kurgu.py        kareler + ses → mp4 (ffmpeg, boru üzerinden)
  kalite.py       senaryo, kurgu ve dosya denetimi
  hafiza.py       içerik hafızası, varyant geçmişi
  depo.py         Supabase'e yükleme
  instagram.py    Reels yayını, jeton yenileme, ölçüm, yorum okuma
  gunluk.py       uçtan uca akış, günün üçlüsü, ölçüm güncelleme
reels/<tarih>/plan.json      günün kararı ve sebepleri
reels/<tarih>/reel-NN/
  senaryo.json  final.mp4  kapak.png  altyazi.srt
  aciklama.txt  etiketler.txt  metadata.json  log.jsonl  ses/
reels/gecmis.json        içerik hafızası — ne anlatıldı
reels/performans.json    ölçüm defteri — ne getirdi
reels/kimlikler.jsonl    yayımlanan her videonun ölçüm kimliği
reels/firsatlar.json     yorumlardan çıkan konu fırsatları
reels/site-olculeri.json GA4'ten elle konan iş ölçüleri (isteğe bağlı)
```

## Maliyet

Seslendirme dışında sıfır. Yapay zekâ çağrısı yok: kanca, çağrı ve açıklama
varyantları elle yazılmış bankalardan geliyor ve seçim deterministik. Bunun
sebebi maliyet değil tutarlılık — üretilen her cümlenin sitedeki veriyle
uyuştuğunu garanti eden tek yol bu.

ElevenLabs karakter başına ücretli: bir video yaklaşık 450 karakter, günde üç
video ~1350 — ayda **40.000 karakter civarı**. Creator planının aylık hakkı
bunun üstünde.
