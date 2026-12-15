# Hocanın sorabileceği sorular

Her cevap 2-4 cümlelik. Sayılar veritabanındaki tam deney sonuçlarından.

## Değerlendirme

**Neden accuracy değil de PR-AUC?**
SECOM'da arıza oranı %6.6. Her örneğe "sağlam" diyen bir model %93 accuracy alır ama tek bir arıza yakalamaz. PR-AUC yalnızca arıza sınıfına bakar: model arıza dediğinde ne kadar haklı (precision), arızaların ne kadarını yakaladı (recall). Rastgele bir modelin PR-AUC'u arıza oranına yakındır: SECOM'da kuramsal olarak yaklaşık 0.07, katlamalarda rastgele skorlarla ölçtüğüm değer 0.083.

**Veri sızıntısı nedir, nasıl önledin?**
Test verisinden bir bilginin eğitime karışmasıdır. Örneğin sensörleri tüm veride seçip sonra çapraz doğrulama yaparsak, seçici test örneklerini önceden görmüş olur ve sonuç şişer. Bende doldurma, ölçekleme, seçim ve sınıflandırıcı tek bir scikit-learn `Pipeline` içinde. Her katlamada pipeline yalnızca eğitim kısmıyla `fit` ediliyor.

**Sızıntı olmadığını nasıl kanıtlarsın?**
Etiketleri rastgele karıştırıp aynı deneyi çalıştırdım. Sensörlerle etiket arasındaki gerçek ilişki kalmadığı için iyi bir sonuç ancak sızıntıyla gelebilir. PR-AUC 0.095 çıktı, rastgele tahmin 0.083. Bu kontrol bir test olarak da duruyor.

**Neden C-MAPSS'te GroupKFold?**
Bir motorun art arda döngüleri birbirine çok benzer. Satırları rastgele bölseydim aynı motorun 100. döngüsü eğitimde, 101. döngüsü testte olurdu. Model motoru tanıyıp ezberlerdi. Motor bazında bölünce test motorları eğitimde hiç görülmüyor.

**Eşik neden 0.5 değil?**
Arıza az olduğu için olasılıklar düşük kalıyor, 0.5 eşiğinde Random Forest hiç arıza demiyordu (F1 = 0). Eşiği `TunedThresholdClassifierCV` ile, eğitim katlamasının içinde ayrı bir 3 katlamalı doğrulamayla F1'i en yükseltecek değer olarak seçtim. Test katlaması bu seçime karışmıyor. Demo modelinde eşik 0.77 çıktı.

**Dengesizliği nasıl ele aldın, neden SMOTE yok?**
Sınıflandırıcılarda `class_weight="balanced"` var: azınlık sınıfındaki her hata daha ağır cezalandırılıyor. SMOTE yapay örnek üretir; projede sentetik veri kullanmama kuralı ve ek bağımlılık eklememe tercihi vardı. Ana metrik PR-AUC olduğu için dengesizlik ölçümde de hesaba katılıyor.

**Sonuçlar tekrarlanabilir mi?**
Bütün rastgele işlemler aynı `SEED=42`'yi kullanıyor. Projeyi temiz bir klasöre kurup C-MAPSS deneyini yeniden çalıştırdım, PR-AUC değerleri üç basamağa kadar aynı çıktı.

## Seçim yöntemleri

**Filter, wrapper ve embedded farkı nedir?**
Filter her sensöre modelden bağımsız, tek başına bir puan verir (ANOVA F-testi gibi), hızlıdır. Wrapper bir modeli farklı sensör kümeleriyle deneyerek arar (RFE, SFS), yavaştır ama sensörlerin birlikte çalışmasını görür. Embedded seçimi model eğitilirken yapar (L1 katsayıları, Random Forest önemi).

**Wrapper'lardan önce neden ANOVA ile 50 sensöre indirdin?**
SFS 590 sensörde her adımda 590 model dener, 30 adımda on binlerce model eder. Önce ANOVA ile 50 sensöre inince süre makul oldu (SECOM'da katlama başına yaklaşık 40 saniye). Bu ön eleme de pipeline içinde, her katlamada yeniden yapılıyor.

**PCA neden "karşıt örnek"?**
PCA sensör seçmez, tüm sensörleri karıştırıp yeni bileşenler üretir. C-MAPSS'te 3 bileşenle bile 0.946 veriyor ama her bileşen 17 sensörün karışımı. Yani sahada yine 17 sensörün hepsini ölçmek gerekir ve hangi sensörün önemli olduğunu söylemez.

**C-MAPSS'te ANOVA, mutual information ve korelasyon neden birebir aynı sonucu verdi?**
Üçü de k=10'da tam olarak aynı 10 sensörü seçti, bunu veritabanından kontrol ettim. C-MAPSS'te arızayla güçlü ilişkili sensörler belirgin, tek başına puan veren her yöntem aynı sıralamaya varıyor. Seçilen küme aynı olunca, geri kalan her şey aynı seed'le çalıştığı için sonuç da aynı.

**Demoda RFE'nin seçtiği 5 sensör (s8, s9, s11, s12, s13) çekirdekten neden farklı?**
C-MAPSS'te birçok sensör aynı bozulmayı farklı yerlerden ölçüyor, birbirleriyle güçlü ilişkili. Biri seçilince öteki yeni bilgi katmıyor, bu yüzden RFE ilişkili sensörlerin yerine başkasını alabiliyor. Sonuç yine 0.945. Önemli olan tek bir doğru küme değil, yeterli bilgiyi taşıyan küçük bir küme.

## Sonuçlar

**"Yeterli k" nasıl tanımlandı?**
PR-AUC'u baseline ortalamasının bir standart sapma altına ulaşan en küçük k. C-MAPSS'te baseline 0.950 ± 0.009, eşik 0.941, RFE/SFS/L1 5 sensörle buna ulaşıyor. SECOM'da baseline'ın sapması büyük (±0.040), eşik 0.118'e iniyor; bu yüzden ölçüt orada cömert. Sunumda SECOM için en iyi sonucun 20-50 sensörde geldiğini vurguluyorum.

**Jaccard kararlılığı nedir, neden SECOM'da düşük?**
İki katlamanın seçtiği sensör kümelerinin kesişiminin birleşimine oranı; 1 birebir aynı, 0 hiç ortak yok. Her yöntem için tüm katlama çiftlerinin ortalamasını aldım. SECOM'da yalnızca 104 arıza örneği var, eğitim verisi biraz değişince sıralama da değişiyor (0.07–0.49). C-MAPSS'te sinyal temiz, kararlılık 0.8–1.0.

**SECOM'da PR-AUC neden bu kadar düşük (0.2)?**
Görev zor: 590 sensörün çoğu gürültü, arıza örneği az ve arızanın nedeni ölçülen sensörlerde tam görünmüyor olabilir. Yine de rastgele modelin yaklaşık üç katı. Projenin sorusu en yüksek skoru almak değil, daha az sensörle aynı ya da daha iyi skoru almak; SECOM'da 50 sensör 590'dan iyi.

**Canlı izlemedeki tek motor genelleme sayılır mı?**
Hayır, tek motor bir gösterim. Genel karşılaştırma çapraz doğrulama sonuçlarında. Canlı izlemede eğitimde görülmemiş 20 motorun herhangi biri oynatılabiliyor.

**Neden kalan ömrü (RUL) tahmin etmedin de sınıflandırma yaptın?**
Ders konusu sınıflandırma üzerinden öznitelik seçimiydi ve iki veri setini aynı düzende kıyaslamak istedim; SECOM zaten ikili etiketli. C-MAPSS'te "son 30 döngüde arıza" etiketi kestirimci bakımda yaygın bir yaklaşım. RUL regresyonu geliştirme fikirlerinden biri olabilir.

## Uygulama

**Neden deneyleri önceden çalıştırıp veritabanına yazdın?**
Tam deney 176 yapılandırma ve yaklaşık 1 saat sürüyor. Arayüz kayıtlı sonuçları anında gösteriyor; tek yöntemlik denemeler ise arka plan görevi olarak birkaç saniyede çalışıyor.

**Veri madenciliği kodu web katmanından neden ayrı?**
Aynı kod komut satırından, API'den ve testlerden çağrılabiliyor. API yalnızca çekirdeği çağırıp JSON döndürüyor, yöntem eklemek için tek yapılacak şey kayıt listesine bir satır eklemek.
