# SensorSelect: baştan sona ne yaptık, neden yaptık

Bu dosya projeyi aşama aşama, basit dille ve örneklerle anlatır. Sunumdan önce baştan sona bir kez okumak için yazıldı.
Kavramlar ilk geçtikleri yerde **kalın** yazılıp kısaca tanımlandı.

## Tek paragrafta proje

Bir makinede onlarca, bazen yüzlerce sensör var. Hepsini izlemek pahalı ve çoğu arıza hakkında bir şey söylemiyor.
Bu projede iki gerçek veri setinde 10 farklı **öznitelik seçimi** (feature selection) yöntemini denedik:
hangi sensörleri tutarsak arızayı hâlâ yakalayabiliyoruz? Sonuçları bir web uygulamasında gösterdik ve
az sensörlü bir modelin bir motoru canlı izleyip arızayı yakaladığını gösterdik.

---

## Aşama 0: Proje iskeleti

**Amaç:** Kod yazmaya başlamadan önce çalışan boş bir uygulama ve düzenli bir klasör yapısı kurmak.

**Ne yaptık:**
- Python 3.13 için sanal ortam (`.venv`) kurduk. Kütüphane sürümlerini `requirements.txt`'te sabitledik.
- FastAPI ile `/api/health` adresi "ok" döndüren boş bir sunucu yazdık.
- SQLite veritabanı şemasını (`schema.sql`) tasarladık: veri setleri, sensörler, deneyler, sonuçlar, modeller, motor okumaları.
- Boş bir HTML sayfası ve 5 sekmeli menü ekledik.

**Neden:**
- **Sanal ortam ve sabit sürümler:** Projeyi başka bir bilgisayara kurduğunda aynı kütüphane sürümleri gelsin, sonuçlar değişmesin diye.
- **İki ayrı katman:** Veri madenciliği kodu (`sensorselect/`) web kodundan (`app/`) baştan ayrı tutuldu. Böylece aynı deney hem komut satırından hem arayüzden çalışabiliyor.

---

## Aşama 1: Veriyi yükleme ve Genel bakış ekranı

**Amaç:** Ham veriyi okuyup veritabanına koymak ve ilk ekranda verinin nasıl göründüğünü göstermek.

**Veri setleri:**
- **SECOM:** Yarı iletken üretim hattı. 1567 üretim örneği, 590 sensör. Örneklerin yalnızca 104'ü (%6.6) arızalı.
- **C-MAPSS FD001:** NASA'nın turbofan motor simülasyonu. 100 motor arızalanana kadar çalıştırılmış, toplam 20631 döngü, 21 sensör ve 3 çalışma ayarı.

**C-MAPSS'te etiketi biz ürettik.** Veride "arıza var/yok" sütunu yok, yalnızca her motorun ne zaman bittiği belli.
Her döngü için **RUL**'u (remaining useful life, kalan ömür) hesapladık: motorun son döngüsünden o döngüyü çıkardık.
RUL 30 ya da daha azsa etiketi "arıza yaklaşıyor" (1) yaptık. Örneğin 150 döngü yaşayan bir motorda 120 ve sonrası 1, öncesi 0.

**Genel bakış ekranında ne var:**
- Sensör sayısı, arıza oranı.
- **Sabit sensörler:** Hep aynı değeri veren sensörler, örneğin SECOM'da 116 tane. Bilgi taşımadıkları için ön işlemede atılıyor.
- **Eksik değer grafiği:** SECOM'da 28 sensörün yarıdan fazlası boş, bunlar da atılıyor.
- **Korelasyon ısı haritası:** Arızayla en ilişkili 20 sensör ve birbirleriyle ilişkileri. En üstte s60 ve s104 var; bunlar daha sonra seçim yöntemlerinin de seçtiği sensörler.

**Karşılaştığımız sorunlar:**
- NASA'nın resmi indirme bağlantısı çalışmadı, aynı dosyaları Kaggle'dan indirdin.
- Veriyi yeniden yüklemek 47 saniye sürüyordu. Silinen veri setine bağlı satırları ararken veritabanı tabloyu baştan sona tarıyordu. Doğru sütunlara **indeks** ekleyince 3 saniyeye indi.

---

## Aşama 2: Değerlendirme motoru ve baseline

**Amaç:** Bir yöntemi adil ve hatasız biçimde ölçecek düzeni kurmak, sonra hiç seçim yapmadan "tüm sensörler" sonucunu almak.

### Ön işleme

Her deneyde aynı 4 adım, bu sırayla:
1. Yarıdan fazlası boş sensörleri at.
2. Kalan boşlukları o sensörün **medyanı** ile doldur. Medyan, aykırı değerlerden ortalamadan daha az etkilenir.
3. Sabit sensörleri at.
4. **Ölçekle:** Her sensörü ortalaması 0, standart sapması 1 olacak şekilde dönüştür. Biri 0–1 arasında, öteki 0–10000 arasında ölçen iki sensör böylece eşit şansla yarışır.

SECOM 590 → 446 sensöre, C-MAPSS 24 → 17 sensöre iniyor.

### Veri sızıntısı ve Pipeline

**Veri sızıntısı** (data leakage), test verisinden bir bilginin eğitime karışmasıdır.
Örnek: Medyanı tüm veriden hesaplayıp sonra veriyi eğitim ve teste bölersek, eğitim aşaması test örneklerinin değerlerini dolaylı olarak görmüş olur.
Sensör seçiminde bu çok daha tehlikeli: sensörleri tüm veride seçersek, seçici test örneklerinde de arızayla ilişkili görünen sensörleri seçer ve sonuç olduğundan iyi çıkar.

Çözüm: Bütün adımları tek bir scikit-learn **Pipeline**'ına koyduk:
`ön işleme → sensör seçimi → sınıflandırıcı`.
Pipeline her seferinde yalnızca eğitim verisiyle öğrenir (`fit`), test verisine yalnızca öğrendiğini uygular. Bir aşçı düşün: tarifi yalnızca eğitim mutfağında öğreniyor, sınav yemeğini görmeden.

### Çapraz doğrulama

**Çapraz doğrulama** (cross-validation): Veriyi parçalara (katlama, fold) bölüp her parçayı sırayla test olarak kullanmak. Tek bir bölmenin şansına kalmamak için.
- **SECOM:** 5 katlama × 3 tekrar = 15 ölçüm. **Stratified**: her katlamada arıza oranı aynı (%6.6) kalsın diye. Arıza az olduğu için sonuçlar oynak, tekrar ile ortalama ve standart sapma güvenilir oluyor.
- **C-MAPSS:** **GroupKFold**, motor bazında 5 katlama. Aynı motorun döngüleri birbirine çok benzer. Satırları rastgele bölseydik model motoru tanıyıp ezberlerdi. Motor bazında bölünce test motorları eğitimde hiç görülmüyor.

### Metrikler

- **PR-AUC (ana metrik):** Precision–recall eğrisinin altındaki alan. **Precision**: model "arıza" dediğinde ne kadar haklı. **Recall**: gerçek arızaların ne kadarını yakaladı. Neden accuracy değil? SECOM'da her şeye "sağlam" diyen model %93 accuracy alır ama hiç arıza yakalamaz. PR-AUC bu modele yaklaşık 0.07 verir.
- **ROC-AUC:** Arızalı bir örneğe sağlamdan yüksek skor verme olasılığı. Dengesiz veride iyimser olabildiği için ek metrik.
- **F1:** Precision ve recall'un dengeli ortalaması, karar eşiğine bağlı.
- **Balanced accuracy:** İki sınıfın doğruluk oranlarının ortalaması.

### Sınıflandırıcılar ve dengesizlik

- **Lojistik regresyon** ve **Random Forest**, ikisi de `class_weight="balanced"` ile. Bu ayar, azınlık sınıfındaki (arıza) her hatayı daha ağır cezalandırır. SECOM'da bir arızayı kaçırmak, bir sağlamı yanlış alarmla işaretlemekten yaklaşık 14 kat pahalı sayılır.
- **Karar eşiği:** Model bir olasılık verir, eşiği geçerse "arıza" der. 0.5 eşiğinde Random Forest hiç arıza demiyordu (F1 = 0). Eşiği **eğitim verisinin içinde**, ayrı bir 3 katlamalı doğrulamayla F1'i en yükseltecek değer olarak seçtik (`TunedThresholdClassifierCV`). Test katlaması bu seçime karışmıyor.

### Baseline ve kontrol

**Baseline** (referans): Hiç seçim yapmadan tüm sensörlerle alınan sonuç. Her yöntemi buna göre değerlendiriyoruz.

| Veri seti | Sınıflandırıcı | PR-AUC |
|---|---|---|
| SECOM | Lojistik regresyon | 0.158 ± 0.040 |
| SECOM | Random Forest | 0.190 ± 0.045 |
| C-MAPSS | Lojistik regresyon | 0.950 ± 0.009 |
| C-MAPSS | Random Forest | 0.946 ± 0.012 |

**Sızıntı testi:** Etiketleri rastgele karıştırdık. Sensörlerle etiket arasında gerçek ilişki kalmadığı için iyi bir sonuç ancak sızıntıyla gelebilirdi. PR-AUC 0.095 çıktı, rastgele skorlarla 0.083. Yani sızıntı yok.

---

## Aşama 3: Seçim yöntemleri, laboratuvar ve önem haritası

**Amaç:** 10 seçim yöntemini aynı düzende çalıştırmak, sensör sayısına (k) göre sonuçları karşılaştırmak.

### Yöntem aileleri

| Aile | Nasıl seçer | Bizim yöntemler | Örnek |
|---|---|---|---|
| **Filter** | Her sensöre modelden bağımsız bir puan verir, en yüksek k'yı alır | ANOVA F-testi, mutual information, korelasyonla gereksiz eleme | ANOVA: arızalı ve sağlam örneklerde sensörün ortalaması ne kadar farklı? |
| **Wrapper** | Bir modeli farklı sensör kümeleriyle deneyerek arar | RFE, Sequential Forward Selection | SFS: önce en iyi tek sensörü seç, sonra ona en çok katkı yapan ikinciyi ekle... |
| **Embedded** | Seçim model eğitilirken olur | L1 lojistik regresyon, Random Forest önemi, permütasyon önemi | L1 gereksiz sensörlerin katsayısını sıfıra iter |
| **Karşıt örnek** | Seçmez, sensörleri karıştırıp yeni bileşen üretir | PCA | 3 bileşenin her biri 17 sensörün karışımı |

Kısa tanımlar:
- **Mutual information:** Sensörü bilmek arıza hakkındaki belirsizliği ne kadar azaltıyor. Doğrusal olmayan ilişkileri de yakalar.
- **Korelasyonla gereksiz eleme:** Sensörleri arızayla ilişkisine göre sıralar, daha önce seçilmiş bir sensörle |r| > 0.9 ilişkili olanı sıranın sonuna atar. Aynı şeyi ölçen iki sensörden birini tutmak için.
- **RFE** (recursive feature elimination): Modeli eğit, en önemsiz sensörü at, tekrar et.
- **Permütasyon önemi:** Bir sensörün değerlerini karıştırınca modelin skoru ne kadar düşüyor. Çok düşüyorsa sensör önemli.

**Wrapper'lar için ön eleme:** SFS 590 sensörde her adımda 590 model dener, çok yavaş. Önce ANOVA ile 50 sensöre indirdik. Bu ön eleme de pipeline içinde, her katlamada yeniden yapılıyor.

**Kayıt listesi:** Bütün yöntemler `registry.py`'deki tek bir listede. Değerlendirme ve API kodunda "yöntem şuysa şunu yap" gibi bir `if` yok. Yeni yöntem eklemek bir satır.

**Hız hilesi:** Filter ve embedded yöntemler sensörleri bir kez sıralayıp ilk k'yı alıyor. Aynı katlamada k=5, 10, 20 için sıralamayı tekrar hesaplamamak için sonucu önbellekte tuttuk.

### Tam deney

2 veri seti × 10 yöntem × k ızgarası (3, 5, 10, 20, 30, 50, 100) × 2 sınıflandırıcı = 176 yapılandırma.
Komut satırından yaklaşık 1 saatte çalıştı, hepsi veritabanında. `--resume` ile yarıda kalırsa kaldığı yerden devam ediyor.

### Laboratuvar ekranı (Ekran 2)

- Her yöntem için k'ya göre PR-AUC eğrisi, baseline kesikli çizgi.
- Özet tablo: en iyi k, en iyi PR-AUC, **yeterli k**, süre.
- **Yeterli k:** PR-AUC'u baseline ortalamasının bir standart sapma altına ulaşan en küçük k. "Tüm sensörlerden istatistiksel olarak ayırt edilemeyecek kadar iyi" anlamında.
- Tek bir yöntemi arayüzden çalıştırma. Deney arka planda çalışıyor, ekran her 3 saniyede bir kontrol ediyor.

### Önem haritası ekranı (Ekran 3)

- **Matris:** Satırlar sensörler, sütunlar yöntemler. Hücre rengi: sensör o yöntemde katlamaların yüzde kaçında seçildi.
- **Oy:** Bir sensör bir yöntemde katlamaların en az yarısında seçildiyse o yöntemden bir oy alır.
- **Ortak çekirdek:** Yöntemlerin en az yarısından oy alan sensörler.
- **Kararlılık (Jaccard):** İki kümenin kesişiminin birleşimine oranı. Örnek: {s1, s2, s3} ve {s2, s3, s4} → ortak 2, toplam 4 → 0.5. Her yöntem için tüm katlama çiftlerinin ortalaması. 1 her katlamada aynı sensörler demek.

### Sonuçlar

**SECOM** (Random Forest):
- 590 sensörün tamamı 0.190. ANOVA 50 sensörle 0.209, korelasyonla eleme 20 sensörle 0.204. Yani sensörlerin çoğu gürültü, seçim sonucu iyileştiriyor.
- Çekirdek: s60, s104, s130.
- Kararlılık düşük (0.07–0.49): arıza örneği az, eğitim verisi biraz değişince seçim değişiyor.

**C-MAPSS** (lojistik regresyon):
- 17 sensörün tamamı 0.950. RFE, SFS ve L1 yalnızca 5 sensörle 0.945.
- Filter yöntemleri biraz geride (k=10'da 0.932). Üçü de birebir aynı 10 sensörü seçti, bu yüzden sonuçları da aynı.
- Çekirdek: s4, s7, s9, s11, s12, s15. Kararlılık 0.8–1.0.
- PCA 3 bileşenle 0.946 ama sensör tasarrufu sağlamıyor.

---

## Aşama 4: Model yönetimi ve canlı izleme

**Amaç:** Beğenilen bir ayarla gerçek bir model eğitip kaydetmek ve az sensörlü modelin bir motoru izlerken arızayı yakaladığını göstermek.

### Demo motorları

Kural: canlı izlemede oynatılan motoru model eğitimde görmemiş olmalı.
100 motordan 20'sini sabit seed ile ayırdık (8, 9, 13, ...). Kaydedilen modeller kalan 80 motorla eğitiliyor.
Neden NASA'nın test dosyası değil? Oradaki motorlar arızadan önce kesiliyor, çoğu son 30 döngüye hiç girmiyor. Demoda uyarı görülmezdi.

### Model yönetimi (Ekran 5)

- Laboratuvardaki pipeline'ı (ön işleme + seçim + sınıflandırıcı + eşik) bir kez eğitip `joblib` ile dosyaya kaydediyoruz.
- Aynı ayarla yeniden eğitince eski model siliniyor.
- **CSV ile toplu tahmin:** Sensör sütunları olan bir CSV yükleyince her satır için risk ve uyarı. Eksik sütun, boş dosya, 10000'den fazla satır gibi durumlarda Türkçe hata.

### Canlı izleme (Ekran 4)

- Motor seçilir, iki model seçilir (A: ANOVA 5 sensör, B: tüm sensörler).
- Her döngüde model yalnızca o döngünün okumasını görüyor ve bir **risk** (arıza olasılığı) veriyor. Risk eşiği geçince kart kırmızıya dönüyor.
- Sensör grafiği: her sensörün motorun ilk 30 sağlıklı döngüsüne göre kaç standart sapma uzaklaştığı. Bozulma başlayınca çizgiler açılıyor.
- Ekran motorun toplam ömrünü önceden göstermiyor, eksen döngüler ilerledikçe büyüyor.

**Motor 8 sonucu:** Motor 150. döngüde arızalanıyor.
- A (5 sensör): ilk uyarı döngü 106, arızadan 44 döngü önce, arıza bölgesinden önce 4 erken uyarı.
- B (17 sensör): ilk uyarı döngü 119, arızadan 31 döngü önce, 1 erken uyarı.

Az sensörlü model daha erken ama biraz daha "tetikte". Bu tek bir örnek; genel kıyas çapraz doğrulamada.

---

## Aşama 5: Cilalama ve README

**Amaç:** Projeyi başkasının bilgisayarında da sorunsuz kurulup çalışır hale getirmek.

**Ne yaptık:**
- **Hata durumları:** Veri yoksa, ham dosya eksikse ya da sunucu kapalıysa her ekran ne yapılacağını Türkçe söylüyor. 300 ms'den uzun isteklerde "Yükleniyor…" göstergesi.
- **Yarıda kalan deneyler:** Sunucu bir deneyin ortasında kapanırsa o deney sonsuza kadar "çalışıyor" görünüyordu. Sunucu açılırken 1 saatten eski bu tür kayıtlar "başarısız" sayılıyor.
- **Tek komutla hazırlık:** `python -m sensorselect.setup` ham veriyi kontrol ediyor, veriyi yüklüyor, demo modellerini eğitiyor. Veri zaten yüklüyse yüklemeyi atlıyor; böylece 1 saatlik deney sonuçları yanlışlıkla silinmiyor.
- **README:** Kurulum, veri indirme, komutlar, proje yapısı, yöntem ve bilinen kısayollar.
- **Temiz kurulum denemesi:** Projeyi boş bir klasöre kopyalayıp README'yi harfiyen izledik. Her şey çalıştı, C-MAPSS sonuçları birebir aynı çıktı. Bu sırada bir sorun yakaladık: bilgisayardaki varsayılan `python` 3.10'du, README'ye `py -3.13` notunu ekledik.

**Testler:** 53 otomatik test. Ham veri yoksa veriye bağlı testler atlanıyor. Testler geçici bir veritabanı kullanıyor, gerçek sonuçlara dokunmuyor.

---

## Aşama 6: Sunum

- **Slaytlar:** `docs/SensorSelect_sunum.pptx`, 13 slayt, konuşma notlarıyla. Grafikler veritabanındaki gerçek sonuçlardan çizildi.
- **Demo senaryosu:** `docs/demo.md`, 5 dakikalık tıklama sırası, söylenecekler, yedek plan.
- **Soru-cevap:** `docs/sorular.md`.

---

## Bilerek kabul ettiğimiz kısayollar

Bunlar hata değil, süre ve basitlik için verilmiş kararlar. Hoca sorarsa açıkça söylemek en iyisi:
- Eşik ayarlamanın ve SFS'nin kendi iç doğrulaması C-MAPSS'te motor gruplarını gözetmiyor. Dış değerlendirme motor bazında olduğu için ana sonuçlar etkilenmiyor, ama iç seçimler biraz iyimser olabilir.
- Model eğitimi arayüzde isteğin içinde çalışıyor. SECOM'da SFS gibi yavaş ayarlarda düğme birkaç dakika bekleyebilir.
- "Yeterli k" ölçütü SECOM'da cömert, çünkü baseline'ın standart sapması büyük.
- Laboratuvardaki süre sütunu, aynı katlamadaki önbellek yüzünden yöntemin en yavaş k'sındaki süreyi gösteriyor.
