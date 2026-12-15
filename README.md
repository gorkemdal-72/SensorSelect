# SensorSelect

Çok sensörlü kestirimci bakımda öznitelik (sensör) seçimi. CME4416 Veri Madenciliği dersi projesi.

Soru şu: bir makinedeki sensörlerin hepsini izlemek yerine birkaçını izlesek arızayı yine yakalayabilir miyiz?
Uygulama 10 seçim yöntemini iki gerçek veri setinde karşılaştırır ve sonucu bir web arayüzünde gösterir.

| Ekran | Ne gösterir |
|---|---|
| Genel bakış | Sensör sayısı, eksik değerler, sınıf dağılımı, arızayla en ilişkili sensörlerin korelasyon haritası |
| Yöntem laboratuvarı | Her yöntem için sensör sayısına (k) göre PR-AUC eğrisi, "yeterli k", tek deney çalıştırma |
| Sensör önem haritası | Hangi sensörü kaç yöntem seçti, katlamalar arası kararlılık (Jaccard), ortak çekirdek sensörler |
| Canlı izleme | Eğitimde görülmemiş bir C-MAPSS motoru döngü döngü oynatılır, az sensörlü ve tüm sensörlü model yan yana uyarı verir |
| Model yönetimi | Model eğitme, kaydetme, silme ve CSV ile toplu tahmin |

## Kurulum

Python 3.13 gerekir. Makinede birden çok Python varsa `python --version` ile kontrol et.
Windows'ta `py -3.13 -m venv .venv` doğru sürümü seçer. Proje kökünde:

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Veriyi indir

Ham veri git'e girmez, elle indirilip `data/raw/` altına konur. Sentetik veri kullanılmaz.

**SECOM** (yarı iletken üretimi, 1567 örnek, 590 sensör):
[UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/179/secom) sayfasından zip'i indir,
`secom.data` ve `secom_labels.data` dosyalarını `data/raw/secom/` içine koy.

**NASA C-MAPSS** (turbofan motor, 100 motor, 21 sensör + 3 çalışma ayarı):
NASA'nın resmi bağlantısı zaman zaman erişilemiyor. Aynı dosyalar Kaggle'da
[behrad3d/nasa-cmaps](https://www.kaggle.com/datasets/behrad3d/nasa-cmaps) adresinde duruyor (Kaggle hesabı gerekir).
Zip'i `data/raw/cmapss/` içine aç. İçinden `CMaps/` klasörü çıkar.

Sonuçta şu dosyalar bulunmalı:

```
data/raw/secom/secom.data
data/raw/secom/secom_labels.data
data/raw/cmapss/CMaps/train_FD001.txt
```

## Çalıştır

```bash
python -m sensorselect.setup
```

Ham veriyi kontrol eder, veritabanına yükler ve canlı izleme için iki demo modelini eğitir
(ANOVA k=5 ve tüm sensörler). Bir dakikadan kısa sürer. Veri zaten yüklüyse yüklemeyi atlar, kayıtlı sonuçlar korunur.

```bash
python -m sensorselect.experiment --resume
```

Tüm yöntem × k × sınıflandırıcı deneylerini çalıştırıp veritabanına yazar. Laboratuvar ve önem haritası bu sonuçları gösterir.
Bu makinede yaklaşık 1 saat sürdü, yalnızca C-MAPSS (`--dataset cmapss_fd001`) yaklaşık 9 dakika. `--resume` sonucu olan deneyleri atlar, yarıda kalırsa kaldığı yerden devam eder.
Diğer seçenekler: `--dataset secom`, `--method anova rfe`, `--k 10`, `--classifier rf`,
`--quick` (3 katlama, küçük k ızgarası, sonuç kaydedilmez; hızlı deneme için).

```bash
python -m uvicorn app.main:app
```

Tarayıcıda <http://localhost:8000> adresini aç.

> `python -m sensorselect.ingest` veriyi sıfırdan yükler ve kayıtlı deney sonuçlarını, modelleri siler. Normalde `setup` yeterlidir.

## Testler

```bash
python -m pytest
```

Testler hızlı modda çalışır ve gerçek veritabanına dokunmaz (geçici bir veritabanı kullanır).
`data/raw/` boşsa veriye bağlı testler atlanır (skip), geri kalanlar yine çalışır.

## Proje yapısı

```
sensorselect/        veri madenciliği çekirdeği, web katmanından bağımsız
  data.py            ham veriyi okur, C-MAPSS'te "son 30 döngüde arıza" etiketini üretir
  preprocessing.py   eksik sütun atma, medyan ile doldurma, sabit sütun atma, ölçekleme
  selectors.py       seçim yöntemlerinin sensör sıralamaları
  registry.py        yöntem ve sınıflandırıcı kayıt listesi, Pipeline kurulumu
  evaluation.py      çapraz doğrulama ve metrikler
  experiment.py      deney komutu, sonuçları veritabanına yazma
  results.py         laboratuvar özetleri
  importance.py      seçim sıklığı, Jaccard kararlılığı, çekirdek sensörler
  models.py          model eğitme, kaydetme (joblib), tahmin
  monitor.py         canlı izleme için motor okumaları ve risk
  setup.py           tek komutla hazırlık
app/main.py          FastAPI uçları, statik dosyaları da sunar
app/static/          HTML, CSS, JavaScript ve Chart.js arayüzü
tests/               pytest testleri
data/                ham veri, SQLite veritabanı, kayıtlı modeller (hepsi git dışında)
```

## Yöntem

**Ön işleme:** %50'den fazla boş sensörleri at, kalan boşlukları medyanla doldur, sabit sensörleri at, ölçekle.

**Seçim yöntemleri:**

| Aile | Yöntemler |
|---|---|
| Referans | Tüm sensörler (baseline) |
| Filter | ANOVA F-testi, mutual information, korelasyonla gereksiz eleme |
| Wrapper | RFE, Sequential Forward Selection (önce ANOVA ile 50 sensöre indirilir) |
| Embedded | L1 (Lasso) lojistik regresyon, Random Forest önemi, permütasyon önemi |
| Karşıt örnek | PCA (seçim değil, çıkarım) |

**Değerlendirme:**
- Sınıflandırıcılar: dengeli sınıf ağırlıklı lojistik regresyon ve Random Forest.
- Karar eşiği eğitim verisinde F1'i en yükseltecek şekilde ayarlanır.
- SECOM'da 5 katlamalı, 3 tekrarlı stratified çapraz doğrulama. C-MAPSS'te motor bazında GroupKFold, aynı motor hem eğitimde hem testte olmaz.
- Ana metrik PR-AUC. Ek olarak ROC-AUC, arıza sınıfı F1, balanced accuracy ve süre.
- Her sonuç baseline (tüm sensörler) ile kıyaslanır.

**Veri sızıntısı yok:** Ön işleme, seçici ve sınıflandırıcı tek bir scikit-learn `Pipeline` içindedir ve her katlamada
yalnızca eğitim kısmında öğrenir. Seçim tüm veride yapılıp sonra CV yapılmaz. Etiketler karıştırıldığında
PR-AUC rastgele seviyeye düşer, bu bir testle kontrol edilir.

**Canlı izleme:** C-MAPSS'in 100 motorundan 20'si sabit seed ile ayrılır. Kaydedilen modeller bu motorları görmeden eğitilir,
canlı izlemede yalnızca bu 20 motor oynatılır.

## Bilinen kısayollar

- Eşik ayarlama ve SFS'nin kendi iç çapraz doğrulaması C-MAPSS'te motor gruplarını gözetmez. Dış değerlendirme yine motor bazındadır.
- Model eğitimi isteğin içinde çalışır. SECOM'da SFS gibi yavaş ayarlarda düğme birkaç dakika bekleyebilir.
- "Yeterli k", baseline ortalamasının bir standart sapma altına ulaşan en küçük k'dır. SECOM'da baseline'ın sapması büyük olduğu için bu ölçüt cömerttir.
