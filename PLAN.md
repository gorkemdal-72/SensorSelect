# SensorSelect · Proje planı

**Konu:** Feature selection in multi-sensor predictive maintenance
**Ders:** CME4416 Data Mining
**Geliştiren:** Görkem (projenin tamamı, Claude Code ile)
**Teslim biçimi:** Çalışan bir uygulama + canlı demo ile sunum

## 1. Ne yapıyoruz

Sensör verisinden arıza tahmini yapan ve **hangi sensörlerin gerçekten gerekli olduğunu** bulan bir web uygulaması.

Uygulama üç soruyu ekranda cevaplıyor:

1. **Kaç sensör yeter?** Tüm sensörlerle kurulan modele en yakın sonucu veren en küçük sensör sayısı.
2. **Hangi yöntem daha iyi?** Filter, wrapper ve embedded seçim yöntemlerinin başarı, süre ve sensör sayısı karşılaştırması.
3. **Az sensörle izleme işe yarıyor mu?** Canlı izleme ekranında, seçilmiş az sayıda sensörle çalışan model ile tüm sensörleri kullanan model aynı motoru izler ve arıza uyarılarını yan yana gösterir.

## 2. Veri setleri

| Veri seti | Uygulamadaki rolü | Boyut |
|---|---|---|
| **SECOM** (UCI) | Yöntem karşılaştırma laboratuvarı. Yüksek boyutlu olduğu için seçimin etkisi en net burada görünür. | 1567 örnek, 590 sensör, yaklaşık %6.6 arıza, çok sayıda boş ve sabit sütun |
| **NASA C-MAPSS FD001** | Canlı izleme demosu. Motorlar döngü döngü "oynatılır", model arızaya yaklaşan motoru yakalar. | 100 motor, 21 sensör + 3 çalışma ayarı. "Son 30 döngüde arıza" etiketine çevrilir. |

İkisi de gerçek açık veri. Sentetik veri üretilmeyecek.

## 3. Uygulama ekranları

| Ekran | İçerik |
|---|---|
| **1. Veri seti genel bakış** | Veri seti seçimi, sensör sayısı, eksik değer oranları, sabit sensörler, sınıf dağılımı, sensör korelasyon ısı haritası |
| **2. Yöntem laboratuvarı** | Yöntem, sensör sayısı (k) ve sınıflandırıcı seçilir. Sonuç: PR-AUC, F1, süre, seçilen sensör listesi. Tüm yöntemler için "k'ya göre başarı" eğrisi. |
| **3. Sensör önem haritası** | Hangi sensör kaç yöntem tarafından seçildi, katlamalar arası kararlılık (Jaccard), ortak çekirdek sensör kümesi |
| **4. Canlı izleme** | C-MAPSS motoru seçilir ve döngü döngü oynatılır. Sensör grafikleri akar, arıza riski göstergesi yükselir. "Seçilmiş sensörlü model" ve "tüm sensörlü model" yan yana. |
| **5. Model yönetimi** | Laboratuvarda beğenilen yöntem ve k ile model eğitilip kaydedilir, canlı izleme bu modeli kullanır. CSV yükleyip toplu tahmin alınabilir. |

Demo sırasında bekleme olmaması için tam deney önceden komut satırından çalıştırılıp veritabanına yazılır. Laboratuvar ekranı kayıtlı sonuçları gösterir, ek olarak tek bir yöntemi anında çalıştırabilir.

## 4. Mimari

```
Tarayıcı (HTML/CSS/JS + Chart.js)
        │  REST API (JSON)
FastAPI backend
  ├── data      veri yükleme, ön işleme
  ├── selection seçim yöntemleri + değerlendirme motoru
  ├── models    model eğitimi, kayıt (joblib), tahmin
  └── monitor   C-MAPSS motor oynatma, risk skoru
        │
SQLite veritabanı
  datasets, sensors, experiments, experiment_results,
  selected_sensors, trained_models, engine_readings, predictions
```

- **Backend:** Python 3.13, FastAPI, scikit-learn, pandas
- **Veritabanı:** SQLite (kurulum gerektirmez). İstenirse PostgreSQL'e geçilebilir.
- **Frontend:** HTML, CSS, JavaScript ve Chart.js. İstenirse React.
- **Uzun işler:** Deney çalıştırma arka plan görevi olarak çalışır, ekranda ilerleme gösterilir.

## 5. Veri madenciliği çekirdeği

Uygulamanın asıl değeri bu kısım. Sunumda hocanın en çok soracağı yer burası.

**Ön işleme (her katlamada ayrı):** %50'den fazla boş sütunları at, sabit sütunları at, medyan ile doldur, ölçekle.

**Referans:** Tüm sensörler, seçim yok.

| Aile | Yöntemler |
|---|---|
| **Filter** | ANOVA F-testi, mutual information, korelasyonla gereksiz sensör eleme |
| **Wrapper** | RFE, Sequential Forward Selection (önce filter ile 50 sensöre indirilerek) |
| **Embedded** | L1 (Lasso) lojistik regresyon, Random Forest önemi, permütasyon önemi |
| **Karşıt örnek** | PCA (seçim değil, çıkarım. Yorumlanabilirliğin kaybolduğunu göstermek için) |

- **Sınıflandırıcılar:** Lojistik regresyon, Random Forest
- **k ızgarası:** 5, 10, 20, 30, 50, 100, tümü
- **Bölme:** SECOM'da tekrarlı stratified 5-fold. C-MAPSS'te motor bazında GroupKFold.
- **Sızıntı yok:** Imputer, scaler ve seçici yalnızca eğitim katlamasında öğrenir, hepsi tek `Pipeline` içinde.
- **Dengesizlik:** `class_weight="balanced"`
- **Metrikler:** Ana metrik PR-AUC. Ek olarak ROC-AUC, arıza sınıfı F1, balanced accuracy, süre, sensör sayısı.
- **Kararlılık:** Katlamalar arası seçilen sensör kümelerinin Jaccard benzerliği.

## 6. Çalışma biçimi

Projenin tamamını Görkem, Claude Code ile birlikte geliştiriyor. Amaç yalnızca çalışan bir uygulama değil, Görkem'in her parçayı anlaması ve sunumda rahatça anlatabilmesi. Bu yüzden:

- Aşamalar sırayla, küçük adımlarla ilerler.
- Her adımda Claude Code önce ne yapacağını ve nedenini anlatır, sonra kodu yazar, sonra nasıl çalıştırılıp kontrol edileceğini gösterir.
- Her aşama sonunda "sunumda bu kısmı nasıl anlatırım" özeti çıkarılır.

Katmanlar birbirinden ayrı tutulur: veri madenciliği çekirdeği tek bir fonksiyon verir (`run_experiment(dataset, method, k, classifier) -> sonuç`), API bunu çağırır, arayüz API'nin JSON çıktısını çizer.

## 7. Aşamalar

| Aşama | İş | Bitti sayılır |
|---|---|---|
| **0. Kurulum** | Repo, venv, FastAPI iskeleti, SQLite şeması, boş frontend | Sunucu açılıyor, boş sayfa geliyor ✔ tamamlandı |
| **1. Veri** | SECOM ve C-MAPSS indirme, veritabanına yükleme, Genel bakış ekranı | Ekran 1 gerçek veriyi gösteriyor ✔ tamamlandı |
| **2. Değerlendirme motoru** | Pipeline, CV, metrikler, baseline | Baseline sonucu veritabanında ✔ tamamlandı |
| **3. Yöntemler + Laboratuvar** | Tüm seçiciler, tam deney komutu, Ekran 2 ve 3 | Tüm yöntemler × k sonuçları ekranda ✔ tamamlandı |
| **4. Model + Canlı izleme** | Model eğitme/kaydetme, motor oynatma, Ekran 4 ve 5 | Demo motoru oynatılıyor, uyarı çıkıyor ✔ tamamlandı |
| **5. Cilalama** | Hata durumları, yükleme ekranları, README, test | Temiz kurulumdan tek komutla çalışıyor ✔ tamamlandı |
| **6. Sunum** | Slaytlar, demo senaryosu, prova | Demo 5 dakikada sorunsuz akıyor ✔ tamamlandı |

## 8. Sunum akışı

1. Problem: çok sensör neden sorun (maliyet, gürültü, overfitting)
2. Uygulama mimarisi ve veri hattı
3. Seçim yöntemleri ve sızıntısız deney düzeni
4. **Canlı demo:** Genel bakış → Laboratuvar (bir yöntemi çalıştır) → Sensör önem haritası → Canlı izleme (az sensörlü model arızayı tüm sensörlü modelle aynı anda yakalıyor)
5. Sonuçlar: "590 sensörden k tanesi yeterli" grafiği
6. Sınırlılıklar ve geliştirme fikirleri

## 9. Riskler

| Risk | Önlem |
|---|---|
| Wrapper yöntemleri 590 sensörde çok yavaş | Önce filter ile 50 sensöre indir. Tam deney önceden çalıştırılıp kaydedilir. |
| SECOM'da arıza örneği az, skorlar oynak | Tekrarlı CV, ortalama ± standart sapma, PR-AUC |
| C-MAPSS'te aynı motor hem eğitimde hem testte | Motor bazında bölme. Canlı izlemede yalnızca eğitimde görülmemiş motorlar oynatılır. |
| Demo sırasında bir şey bozulur | Kayıtlı sonuçlarla çalışan demo modu ve yedek ekran kaydı |
| Veri indirme engeli | `data/raw/` altına elle koyma talimatı README'de |
