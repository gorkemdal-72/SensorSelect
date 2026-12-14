# SensorSelect · Claude Code notları

CME4416 Data Mining dersi projesi. Konu: "Feature selection in multi-sensor predictive maintenance". Proje çalışan bir web uygulaması olarak teslim edilip canlı demo ile sunulacak. Ayrıntılı plan, ekranlar, mimari ve aşamalar `PLAN.md` içinde. Her oturumda önce onu oku ve hangi aşamada olduğumuzu kontrol et.

## Kiminle çalışıyorsun

Görkem, Dokuz Eylül Üniversitesi Bilgisayar Mühendisliği öğrencisi. Backend tarafında deneyimli (Java, Spring Boot, REST API), Python ve React de biliyor. Veri madenciliği ve makine öğrenmesi tarafında öğreniyor. Projeyi tek başına geliştiriyor ve sonunda hocaya kendisi anlatacak. Bu yüzden her şeyi **anlayarak** ilerlemek istiyor. Hızdan önce anlaşılırlık gelir.

## Çalışma biçimi (her adımda uygula)

1. **İlk oturumda:** `PLAN.md` ve bu dosyayı oku. Projenin amacını ve yapacağımız işi kendi cümlelerinle kısaca özetle. Belirsiz gördüğün bir şey varsa sor. Sonra Aşama 0 için adım listesini çıkar ve onay bekle.
2. **Her adımdan önce:** Ne yapacağını ve neden gerektiğini Türkçe, sade 2-5 cümleyle anlat.
3. **Yeni bir kavram geçtiğinde** (ör. veri sızıntısı, PR-AUC, RFE, mutual information, GroupKFold, Pipeline): Kısa bir tanım ver, projeden somut bir örnekle açıkla. Formül gerekiyorsa sezgisini de anlat.
4. **Kodu yazarken:** Küçük parçalar halinde ilerle. Tek seferde çok sayıda dosya oluşturma. Kodun içine yalnızca gerçekten gerekli yorumları koy, açıklamayı sohbette yap.
5. **Her adımdan sonra:**
   - Hangi dosyaları oluşturduğunu veya değiştirdiğini ve her birinin görevini listele.
   - Görkem'in kendisinin çalıştıracağı komutu ve beklenen çıktıyı göster.
   - Bir sonraki adımı söyle ve onay bekle.
6. **Her aşamanın sonunda:** "Sunumda bu kısmı nasıl anlatırım" başlığıyla 3-5 maddelik özet ver. Hocanın sorabileceği 1-2 soruyu ve cevabını ekle.
7. Görkem bir şeyi anlamadığını söylerse daha basit bir anlatımla ve farklı bir örnekle tekrar açıkla.
8. Bir aşama bitince `PLAN.md` içindeki ilgili satırın yanına "✔ tamamlandı" yaz.

## Teknik çerçeve

- Python 3.13, proje kökünde `.venv`. Bağımlılıklar `requirements.txt` içinde sürümleriyle sabit.
- Backend: FastAPI + uvicorn. Veritabanı: SQLite. ML: pandas, numpy, scikit-learn, joblib.
- Frontend: HTML, CSS, JavaScript ve Chart.js. Backend statik dosyaları sunar.
- Yeni ağır bir bağımlılık (xgboost, imbalanced-learn, React build zinciri vb.) eklemeden önce sor.
- Veri madenciliği kodu (ön işleme, seçiciler, değerlendirme) web katmanından bağımsız bir pakette durur. API yalnızca onu çağırır. Böylece deneyler komut satırından da çalışır.

## Kurallar

- **Veri sızıntısı yok.** Imputer, scaler ve her seçici yalnızca eğitim katlamasında fit edilir. Hepsi tek bir `sklearn.pipeline.Pipeline` içinde, CV döngüsünün içinde çalışır. Seçimi tüm veride yapıp sonra CV yapmak yasak.
- C-MAPSS'te bölme motor (`unit`) bazında yapılır. Canlı izlemede yalnızca eğitimde görülmemiş motorlar oynatılır.
- Sabit `SEED`. Her rastgele işlem bu seed'i kullanır.
- Ana metrik PR-AUC. Her sonuç baseline (tüm sensörler) ile kıyaslanır.
- Her seçim yöntemi tek bir kayıt listesine eklenir. Değerlendirme ve API kodu yönteme özel `if` içermez.
- Sentetik veri üretme. Yalnızca SECOM ve C-MAPSS gerçek verisi kullanılır. Ham veri `data/raw/` altında durur ve git'e girmez.
- Tam deney komut satırından önceden çalıştırılıp veritabanına yazılır. Arayüz kayıtlı sonuçları gösterir, tek yöntemlik çalıştırmalar arka plan görevi olarak yürür.
- Kod tanımlayıcıları İngilizce. Arayüz metinleri, README, hata mesajları ve tüm açıklamalar Türkçe.
- Uzun süren deneyler için `--quick` seçeneği olsun (az katlama, küçük k ızgarası). Testler bunu kullanır.
