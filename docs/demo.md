# Demo senaryosu (5 dakika)

Slayt 7 ("Canlı demo") ekrandayken uygulamaya geç. Slayt 8'e demo bitince dön.

## Sunumdan önce (10 dakika önce)

1. Sunucuyu `--reload` olmadan başlat. Böylece bir dosya kaydedilse bile sunucu demo ortasında yeniden başlamaz:

   ```bash
   .venv\Scripts\python.exe -m uvicorn app.main:app
   ```

2. Tarayıcıda <http://localhost:8000> adresini aç ve **Ctrl+F5** ile önbelleksiz yenile. Sağ üstte yeşil "Sunucuya bağlı" görünmeli.
3. Hızlı kontrol:
   - **Canlı izleme:** Model A "ANOVA F-testi, k=5", Model B "Tüm sensörler" olmalı. Değilse şunu çalıştır:

     ```bash
     .venv\Scripts\python.exe -m sensorselect.setup
     ```

   - **Laboratuvar:** Grafikte eğriler görünmeli. Boşsa tam deney sonuçları veritabanında yok demektir.
4. Her sekmeyi bir kez aç ve **Genel bakış** sekmesine geri dön. İlk açılışta veri yükleniyor, demoda beklememek için önceden ısıt.
5. Tarayıcıyı tam ekran yap (F11) ve yakınlaştırmayı %110–125 yap. Arka sıralardan da okunsun.
6. Yedek ekran kaydı hazır olsun (aşağıda "Bir şey bozulursa").

## Akış

| Süre | Ekran | Ne yapılır | Ne söylenir |
|---|---|---|---|
| 0:00 | Genel bakış | SECOM seçili. Kartları göster. | "1567 üretim örneği, 590 sensör, arıza yalnızca %6.6. 116 sensör hiç değişmiyor, 28'inin yarıdan fazlası boş." |
| 0:30 | Genel bakış | Korelasyon ısı haritasını göster. | "Arızayla en ilişkili sensörler en üstte: s60 ve s104. Birazdan bunları seçim yöntemlerinin de seçtiğini göreceğiz." |
| 1:00 | Laboratuvar | Veri seti SECOM, sınıflandırıcı **Random Forest**. Eğriyi göster. | "Her çizgi bir yöntem. Kesikli siyah çizgi 590 sensörün tamamı. 20–50 sensörde birçok yöntem tüm sensörleri geçiyor." |
| 1:40 | Laboratuvar | Veri setini **C-MAPSS**, sınıflandırıcıyı **Lojistik regresyon** yap. Yöntem **RFE**, k **5**. **Yeniden çalıştır**'a bas. | "Şimdi bir deneyi canlı çalıştırıyorum: 5 katlama, her katlamada seçim yalnızca eğitim kısmında yapılıyor." |
| 1:50 | Laboratuvar | Yaklaşık 6 saniyede sonuç gelir: s8, s9, s11, s12, s13, hepsi 5/5. Kartları ve sensör çiplerini göster. | "PR-AUC 0.945, tüm sensörlerle 0.950. Parantezdeki sayılar sensörün 5 katlamanın kaçında seçildiği. RFE her katlamada aynı 5 sensörü seçti." |
| 2:30 | Önem haritası | SECOM, k=10. Çekirdek sensörleri ve matrisi göster. | "Sekiz yöntemin en az dördü s60, s104 ve s130'u seçti. Ama sağdaki kararlılık düşük: SECOM'da her katlama farklı sensör seçiyor." |
| 3:00 | Önem haritası | Veri setini **C-MAPSS** yap, k'yı **5** seç (varsayılan 10 gelir). | "C-MAPSS'te tablo neredeyse tamamen koyu. Yöntemler hep aynı 6 sensörde anlaşıyor, kararlılık 0.8–1.0." |
| 3:30 | Canlı izleme | Motor 8, Model A = ANOVA k=5, Model B = Tüm sensörler. Hız **2×**, **Oynat**. | "Bu motoru model eğitimde hiç görmedi. Her döngüde iki model de yalnızca o anki okumayı görüyor." |
| 3:50 | Canlı izleme | Oynatma sürerken sensör grafiğini göster. | "Alttaki grafikte seçilen 5 sensörün sağlıklı dönemden nasıl uzaklaştığı görülüyor." |
| 4:10 | Canlı izleme | Kartlar kırmızıya döner, oynatma döngü 150'de biter. Özeti oku. | "5 sensörlü model arızayı 44 döngü önce, 17 sensörlü model 31 döngü önce yakaladı. Bedeli 4 erken uyarı." |
| 4:40 | — | Slayt 8'e dön. | "Şimdi sonuçların tamamına bakalım." |

Oynatma 2× hızda yaklaşık 18 saniye sürer. Zaman darsa hızı **5×** yap, yaklaşık 6 saniye.

## Yapma

- **SECOM'da SFS ya da permütasyon önemi çalıştırma.** Katlama başına 15–40 saniye, 15 katlama dakikalar sürer.
- **`python -m sensorselect.ingest` çalıştırma.** Veriyi sıfırdan yükler ve tüm deney sonuçlarını siler. Hazırlık için yalnızca `setup` kullan.
- **Model yönetiminde demo modellerini silme.** Silersen `setup` komutu onları yeniden eğitir.

## Bir şey bozulursa

| Belirti | Çözüm |
|---|---|
| "Sunucuya ulaşılamıyor" | Terminalde sunucuyu yeniden başlat, sonra Ctrl+F5. |
| Laboratuvarda deney "Çalışıyor…"da takıldı | Bekleme, sonucu zaten kayıtlı olan başka bir ayara geç. Eski sonuç ekranda kalır. |
| Canlı izlemede model yok | `python -m sensorselect.setup` (yaklaşık 10 saniye). |
| Ekran eski görünüyor | Ctrl+F5. |
| Hiçbiri olmuyor | Yedek ekran kaydını oynat, sonuçlar slayt 8–11'de de var. |

**Yedek ekran kaydı:** Provada bu akışı baştan sona bir kez kaydet. Windows'ta Xbox Game Bar ile **Win+Alt+R** kaydı başlatıp durdurur. Kayıt `Videolar\Yakalamalar` klasörüne düşer.
