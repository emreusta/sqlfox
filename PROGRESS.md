# PROGRESS: SQLFox planı ve geliştirme günlüğü

**Teslim:** 28 Aralık 2026 · **Program:** For Engineers (AI-Powered Engineer)
**Şu anki aşama:** INTENT.md, kurallar ve bu plan 26 Aralık 2026'da onaylandı. Uygulama, ölçüm ve video tamamlandı, GitHub deposu açıldı; form teslimi kaldı.

## Mimari

```
Web arayüzü ──> FastAPI ──> Akış (sıradan kod)
                              ├─> İnceleme agent'ı ──> kural arama, statik kontrol
                              └─> Formatter agent'ı ─> formatlayıcı, anlam karşılaştırma
                                        │
                     Hook'lar her model ve araç çağrısını denetler, trace yazar
                                        │
                     SQLite: kurallar, geçmiş, geri bildirim, trace'ler
                                        │
                     Model: Ollama <─ .env ─> Google AI Studio
```

| Bileşen | Görevi | Seçim ve nedeni |
| --- | --- | --- |
| Arayüz | SQL girişi, bulgular, önce/sonra farkı, format kuralları sayfası, metrik sayfası | HTML ve JavaScript; ayrı derleme adımı gerekmez |
| API | Arayüz ile agent'ları bağlar | FastAPI |
| İnceleme agent'ı | Bulguları yapılandırılmış biçimde üretir | Pydantic AI: Ollama ve Gemini'yi, Hook'ları ve yapılandırılmış çıktıyı destekler |
| Formatter agent'ı | Yazılan kuralı ayara çevirir; formatlamayı kendi yazdığımız kod yapar | Pydantic AI; SQLFluff neden kullanılmadı: günlük |
| Anlam kontrolü | Önceki ve sonraki sorguyu parça parça karşılaştırır | Kendi kodumuz; ağaç karşılaştırmasından daha sıkı |
| Veri ve hafıza | Kurallar, geri bildirim, trace | SQLite; ayrı sunucu gerekmez |
| Değerlendirme | Test setini puanlar | Pydantic Evals |

İki agent'ın sırasını model değil kod belirler. Küçük bir yerel modelle bu daha öngörülebilirdir ve test edilmesi kolaydır.

**Format kurallarının düzenlenmesi:** Kullanıcının yazdığı cümleyi formatter agent'ı, izin verilen seçeneklerden oluşan bir ayara çevirir. Arayüz ayarı ve örnek çıktıyı gösterir; kullanıcı onaylayınca kural SQLite'a kaydedilir. Harf, girinti ve `WHERE 1=1` ayarları düğme ya da listeden seçilir, model kullanılmaz. Formatlama her seferinde kayıtlı ayarla ve kodla yapılır; böylece aynı SQL aynı sonucu verir.

**`WHERE 1=1` ve anlam kontrolü:** Karşılaştırmada yalnızca formatter'ın eklediği `1=1` ve gerektirdiği parantez yok sayılır; başka her fark reddedilir. `OR` içeren sorgular test setinde ayrıca yer alır.

## Kurs konuları

| Alan | Konu | Nerede kullanılıyor |
| --- | --- | --- |
| Context | System prompt, context engineering | Her agent'ın kendi yönergesi; yalnızca ilgili kurallar eklenir |
| Context | RAG (hybrid search) | Kurallarda anahtar kelime ve anlam araması |
| Context | Hafıza | Kabul ve reddedilen bulgular sonraki incelemeye taşınır |
| Action | Tool'lar, iki agent | Kural arama, yazılan kuralı ayara çevirme, statik kontrol, format ve anlam karşılaştırma |
| Control | Hook'lar | Gizli bilgi maskeleme, boyut sınırı, anlamı değişen çıktıyı engelleme |
| Control | Observability | Her çalışmanın adımları, süresi ve token sayısı |
| Control | **Evaluation (derinlemesine)** | Puanlı test seti ve karşılaştırmalar |

**Derinlemesine konu: evaluation.** 64 uydurma sorgu (bir bölümü hatasız) ve 28 kural cümlesi. Karşılaştırmalar: yalnızca kod, kod ve agent, bağlamsız agent, araç çağıran agent, yalnızca model. Gemini karşılaştırması API anahtarı eklenince yapılacak.

## Geliştirme adımları

- [x] 1. INTENT.md, plan ve kural taslağının (rules/oracle-sql.md) onayı
- [x] 2. Fizibilite: SQLFluff'ın Oracle örneklerinde denenmesi, yerel modelin hız ve kalite ölçümü
- [x] 3. Kuralların uygulamaya aktarılması, uydurma şema ve test seti
- [x] 4. İnceleme agent'ı, RAG ve hafıza
- [x] 5. Formatter agent'ı, düzenlenebilir kurallar ve anlam kontrolü
- [x] 6. Hook'lar ve trace'ler
- [x] 7. Web arayüzü ve metrik sayfası
- [x] 8. Değerlendirme, yöntem karşılaştırması ve iyileştirme (Gemini karşılaştırması yapılmadı, API anahtarı yok)
- [x] 9. Tek komutla başlatma ve temiz bir kopyada deneme
- [x] 10. README'nin tamamlanması ve HyperFrames ile video demo
- [x] 11. Gizli bilgi taraması ve herkese açık GitHub deposu
- [ ] 12. Form teslimi (proje sahibi)

**Teslimden sonra yapılacaklar:** (1) PL/SQL paket ve prosedürleri, (2) Oracle dışındaki lehçeler.

## Kabul kriterleri takibi

| # | Kriter | Durum | Kanıt ya da eksik |
| --- | --- | --- | --- |
| 1 | Kendi konusu, gerçek ihtiyaç | Tamam | [INTENT.md](INTENT.md), 26 Aralık 2026'da onaylandı |
| 2 | Birlikte çalışan en az üç bileşen | Tamam | Arayüz, API, iki agent, arama ve hafıza, değerlendirme: `app/`, `eval/` |
| 3 | Üç alan, biri derinlemesine; README'de yerleri yazılı | Tamam | README "Kullanılan kurs konuları"; derin konu `eval/` |
| 4 | Yayında ya da tek komutla başlıyor; yapay zekâ videosu (müzik, altyazı, geçiş) | Tamam | `python start.py` temiz kopyada denendi; `demo/demo.mp4` |
| 5 | Ölçülmüş sonuç | Tamam | README "Ölçülen sonuçlar", `eval/results/ozet.json` |
| 6 | Herkese açık GitHub deposu ve dört dosya | Tamam | https://github.com/emreusta/sqlfox |
| 7 | Şirket verisi, parola ve anahtar yok | Tamam | Commit öncesi tarandı: ad, şirket, anahtar yok; `.env` ve veritabanları `.gitignore` içinde |

## Riskler

- **Yerel model yavaş ya da yetersiz olabilir.** Geliştirme bilgisayarında ayrı GPU yok (Ryzen 7 5700U, 38,8 GB bellek). `qwen3.5:4b` ile ortanca 23,1 sn ölçüldü; çok adaylı sorgu bir dakikayı geçebiliyor.
- **Disk dar.** 15,6 GB boş alan var; model ve Docker imajları birlikte sığmayabilir. Bu yüzden Docker kullanılmadı.
- **Gemini'ye geçilirse SQL bilgisayardan çıkar.** Şirket SQL'i için kullanımdan önce şirket politikası ve servis koşulları kontrol edilmeli.
- **Oracle'a özgü sözdizimi tam ayrıştırılamayabilir.** Ayrıştırılamayan sorguda anlam kontrolü yapılamaz; arayüz bunu açıkça söyleyecek.

## Karar günlüğü

| Tarih | Karar | Neden | Karar veren |
| --- | --- | --- | --- |
| 26.12.2026 | For Engineers programı | | Proje sahibi |
| 26.12.2026 | Konu: SQL inceleme ve formatter, iki agent | Hatalar geç bulunuyor, herkes farklı yazıyor | Proje sahibi |
| 26.12.2026 | Oracle, web arayüzü, kullanıcı kendi ekibi | | Proje sahibi |
| 26.12.2026 | Önce Ollama, gerekirse Google AI Studio | Geçiş zahmetli olmayacaksa yerelden başlamak | Proje sahibi |
| 26.12.2026 | Dört belge onaydan önce birlikte taslak olarak oluşturuldu | Proje sahibi başlangıç dosyalarını istedi; rehber metninde sıra onaylarla ilerliyor | Agent |
| 26.12.2026 | Önce SQL, PL/SQL sonraki aşamada | | Proje sahibi |
| 26.12.2026 | Kural taslağını agent hazırlar | | Proje sahibi |
| 26.12.2026 | Format kuralları uygulamadan yazılarak değiştirilebilir, girinti seçilebilir | | Proje sahibi |
| 26.12.2026 | Harf ayarı kolayca değişir; iki koşulda `WHERE 1=1` kullanılır | | Proje sahibi |
| 26.12.2026 | Virgül satır başında, `AND`/`OR` bir seviye indentli varsayılan yapıldı | Proje sahibinin örnek SQL'i bu biçimde | Agent önerdi, proje sahibi onayladı |
| 26.12.2026 | PL/SQL ve diğer lehçeler teslimden sonra; planın kalanı onaylandı | | Proje sahibi |
| 26.12.2026 | SQLFluff ve SQLGlot yerine kendi formatlayıcımız ve anlam kontrolümüz | SQLFluff kısa `WHERE` satırını bölmüyor, `1=1` eklemiyor, tablo ile kolon harfini ayırmıyor, MERGE'i kötü bölüyor | Agent |
| 26.12.2026 | Yerel modelde araçlar varsayılan olarak kapalı | Model, bilgi istekte olsa da araç çağırıyor; süre yaklaşık iki katına çıkıyor | Agent |
| 26.12.2026 | Docker yerine `python start.py` | Diskte 15 GB boş yer vardı; Ollama imajı ve modeller birlikte sığmayabilirdi | Agent |
| 26.12.2026 | P01 ve P05 kararı agent'tan koda taşındı | İkisi de sorgu metninden kesin bilinebiliyor; model burada hata yaptı | Agent |
| 26.12.2026 | Projenin adı SQLynx, logosu vaşak | SQL ve lynx (vaşak) | Proje sahibi |
| 26.12.2026 | Ad SQLFox, logo tilki olarak değişti | SQLynx adında bir ürün zaten var | Proje sahibi |

## Geliştirme günlüğü

### 26 Aralık 2026: Başlangıç

- Rehber okundu, yedi kriter takip tablosuna aktarıldı.
- INTENT.md, PROGRESS.md, AGENTS.md, CLAUDE.md, README.md, .gitignore ve .env.example oluşturuldu.
- Güncel sürümler PyPI'dan kontrol edildi: pydantic-ai ve pydantic-evals 2.84.0, fastapi 0.168.5, sqlfluff 4.6.1, sqlglot 30.41.0. Kurulum yapılmadı.
- Belgelerden doğrulandı: Pydantic AI, Ollama ve Gemini'yi model adıyla seçiyor ve Hook desteği var; SQLFluff'ın Oracle lehçesi var. SQLGlot yorumları her zaman birebir korumuyor, bu yüzden formatlama yerine karşılaştırmada kullanılması önerildi.
- Proje sahibi kapsamda değişiklik istedi: PL/SQL kapsam dışı olmaktan çıkarılıp ikinci aşama yapıldı.
- Kural taslağı yazıldı (rules/oracle-sql.md). Kuralların SQLFluff ile ne ölçüde uygulanabildiği henüz denenmedi.
- Düzenlenebilir format kuralları tasarıma eklendi. SQLFluff 4.6.1'in varsayılan ayar dosyasında girinti türü ve boyutu, virgül konumu, operatör konumu, JOIN girintisi ve satır uzunluğu ayarlarının bulunduğu görüldü. Oracle sorgularındaki çıktısı ve girinti seviyesinin ne kadar serbest ayarlanabildiği henüz denenmedi.
- Harf seçimi ve `WHERE 1=1` kuralı tasarıma eklendi. İkisi de fizibilite adımında denenecek: tablo ve kolon harfinin ayrı ayarlanması ve `1=1` eklenmesi için SQLFluff dışında ek kod gerekebilir.

### 26 Aralık 2026: Geliştirme

**Yapılanlar:** formatlayıcı ve anlam kontrolü, 23 inceleme kuralı, iki agent, hybrid search, geri bildirim hafızası, Hook'lar, trace kaydı, web arayüzü, test seti, tek komutla başlatma.

**İşe yaramayanlar ve düzeltmeler**

- **Model düşünmeyi kapatmadı.** İki adaylı inceleme 147 saniye sürdü. `thinking=False` Ollama'da etkisizdi; `reasoning_effort: none` ile 71 saniyeye indi. Araçlar da kapatılınca tek adaylı sorgularda ortanca yaklaşık 25 saniye oldu.
- **Model doğru gerekçe yazıp ters işaretledi.** `gecerli: true/false` alanını "sorgu geçerli" diye anladı; geliştirme setinde yakalama %64'te kaldı. Alan `sorun_var` / `sorun_yok` yapıldı ve her kurala iki yönlü ölçüt eklendi. Yakalama %93, isabet %100 oldu (16 geliştirme sorgusu).
- **İlk test ölçümünde agent, sade kod taramasını geçemedi** (tam doğru sorgu: agent 21/26, kod 22/26). Kesin bilinebilen iki kural koda taşındı. Test sonuçları görüldüğü için ölçüm yeni yazılmış sorgularla tekrarlandı.
- **Yazılan kurallarda model gereksiz çekindi** (%83, hedef %90). Doğru ayarı bulup "anlaşılmadı" dedi. Yönerge düzeltildi, yeni cümlelerle tekrar ölçüldü.
- `embeddinggemma` indirmesi ilk denemede ağ hatası verdi, ikincide tamamlandı.
- **Son ölçüm** (22 görülmemiş sorgu, 12 cümle): yakalama %87, isabet %93, tam doğru sorgu 19 (yalnızca kod: 18), kural anlama %92. Bütün hedefler tuttu; agent'ın koda göre kazancı yalnızca 1 sorgu.
- **Agent çalışmayacak düzeltmeler önerdi.** Video için ekran çekerken görüldü: önerilen sorguda `LEFT JOIN` silinmişti. Puanlama yalnızca kararı ölçtüğü için bunu yakalamadı. Artık `suggestion_ok` öneriyi denetliyor; öneri yoksa ya da geçemezse kuralın genel örneği gösteriliyor. Aynı sorguya yakın ikinci çalıştırmada model üç bulguya da öneri yazmadı; yerel modelin düzeltme önerileri zayıf. Bu değişiklik agent'ın kararını etkilemez, ölçüm bu yüzden tekrarlanmadı.
