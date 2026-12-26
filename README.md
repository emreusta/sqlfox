<img src="app/static/logo.svg" alt="SQLFox tilki logosu" width="96">

# SQLFox

**Oracle SQL inceleme ve format agent'ları**

Oracle SQL'deki hataları erken bulmak ve ekipte ortak bir yazım biçimi sağlamak için iki yapay zekâ agent'ı içeren bir web uygulaması. Neden ve kimin için geliştirildiği [INTENT.md](INTENT.md) dosyasındadır.

**Video demo:** [demo/demo.mp4](demo/demo.mp4)

![İnceleme ekranı](demo/assets/2-format.png)

## Ne yapar

- **İnceleme agent'ı:** Kod taraması kesin hataları anında bulur. Bağlama göre değişen adayları agent değerlendirir; sorun saymadığını eler, saydığına gerekçe yazar ve düzeltme önerir. Öneri kodla denetlenir; öneri yoksa ya da denetimi geçemezse kuralın genel örneği gösterilir. Verdiğiniz kabul ve ret kararlarını sonraki incelemelerde kullanır.
- **Formatter agent'ı:** SQL ortak biçime getirilir. Büyük/küçük harf, girinti, virgül ve `WHERE 1=1` tek tıkla değişir. Kuralı kendi cümlenizle de yazabilirsiniz: "virgül satır sonunda olsun". Agent bunu ayara çevirir ve kaydetmeden önce sonucu gösterir.
- **Anlam kontrolü:** Formatlanmış SQL, özgün SQL ile parça parça karşılaştırılır. Fark varsa sonuç gösterilmez.

Uygulama veritabanına bağlanmaz ve SQL çalıştırmaz. Kurallar: [rules/oracle-sql.md](rules/oracle-sql.md).

## Nasıl çalıştırılır

```
python start.py
```

Gerekenler: Python 3.11+ ve yerel agent için [Ollama](https://ollama.com/download). Komut kütüphaneleri kurar, modelleri indirir (ilk seferde yaklaşık 4 GB) ve `http://localhost:8000` adresini açar. Ollama yoksa formatlama ve kod taraması yine çalışır.

**Google AI Studio ile kullanmak:** `.env.example` dosyasını `.env` adıyla kopyalayın, `LLM_MODEL=google:<model>` ve `GOOGLE_API_KEY` değerlerini yazın. Kod değişikliği gerekmez. Bu geçiş henüz gerçek bir anahtarla denenmedi. Bu durumda incelenen SQL Google'a gönderilir.

## Kullanılan kurs konuları

| Alan | Konu | Nerede ve nasıl |
| --- | --- | --- |
| Context | System prompt | `app/agents.py`: iki agent'ın yönergeleri; SQL'in veri olduğu, talimat olmadığı belirtilir |
| Context | Context engineering | `app/flow.py` `review_prompt`: modele yalnızca adayların kuralı, sorun var/yok ölçütü, ilgili tablolar ve benzer kararlar gider |
| Context | RAG (hybrid search) | `app/rag.py`: SQLite FTS5 ve embedding sonuçları reciprocal rank fusion ile birleşir. `kural_ara` aracı bunu kullanır |
| Context | Hafıza | `app/rag.py` `similar_feedback`: ekibin benzer koddaki kabul ve ret kararları isteme eklenir |
| Action | İki agent | `app/agents.py`: Pydantic AI ile `review_agent` ve `format_agent`, yapılandırılmış çıktı |
| Action | Tool'lar | `app/agents.py`: `kural_ara`, `tablo_bilgisi`, `onizle`. Yerel modelde varsayılan olarak kapalı, bulutta açık (nedeni aşağıda) |
| Control | Hook'lar | `app/hooks.py`: gizli bilgiyi modele gitmeden maskeler, istek ve araç sayısını sınırlar, trace yazar |
| Control | Observability | `app/db.py` ve İzler sayfası: her adımın süresi, token sayısı ve hook müdahaleleri |
| Control | **Evaluation (derinlemesine)** | `eval/`: 64 sorgu, 28 yazılı kural, ayrı geliştirme ve test bölümleri, beş yöntemin karşılaştırması |

## Ölçülen sonuçlar

Ölçüm, geliştirme sırasında ayar için kullanılmayan 22 uydurma sorgu ve 12 kural cümlesiyle yapıldı (`qwen3.5:4b`, ekran kartı kullanmadan, dizüstü bilgisayarda). Anlam koruma ve format uyumu ise 64 sorgunun tamamı dörder format ayarıyla formatlanarak ölçüldü.

| Ölçüt | Sonuç | Hedef |
| --- | --- | --- |
| Yakalama | %87 (15 hatadan 13'ü bulundu) | %80 |
| İsabet | %93 (14 bulgudan 13'ü gerçek) | %70 |
| Anlam koruma | %100 (256 formatlı çıktı) | %100 |
| Format uyumu | %100 (256 formatlı çıktı) | %95 |
| Yazılan kuralı anlama | %92 (12 cümleden 11'i) | %90 |
| Agent süresi | ortanca 23,1 sn | hedef konmadı |

Aynı 22 sorguda yöntem karşılaştırması:

| Yöntem | Yakalama | İsabet | Tam doğru sorgu | Ortanca süre |
| --- | --- | --- | --- | --- |
| Yalnızca kod (adayların hepsi kabul) | %100 | %79 | 18 | anında |
| **Kod ve agent (uygulamadaki)** | %87 | %93 | 19 | 23,1 sn |
| Kod ve araç çağıran agent | %87 | %93 | 19 | 74,2 sn |
| Kod ve agent, kural ve tablo bilgisi olmadan | %73 | %92 | 17 | 17,9 sn |
| Yalnızca model, kod taraması olmadan | %67 | %46 | 10 | 12,9 sn |

- Agent yanlış alarmı 4'ten 1'e indirdi, ama 2 gerçek hatayı da eledi. Elenen adaylar arayüzde ayrı bir listede görünür. Koda göre kazanç yalnızca 1 sorgudur; bu kadar küçük bir sette kesin üstünlük sayılmaz.
- Modele kural ve tablo bilgisi vermek yakalamayı %73'ten %87'ye çıkardı. Araç çağırmak sonucu değiştirmedi, süreyi yaklaşık üç katına çıkardı; bu yüzden yerel modelde kapalıdır.
- İlk ölçümde (26 başka sorgu) agent 21, yalnızca kod 22 sorguyu tam doğru bildi; kural anlama %83 ile hedefin altındaydı. Hatalar görülünce iki kural koda taşındı, yönerge düzeltildi ve ölçüm yeni yazılmış sorgularla tekrarlandı. İki setin soruları farklı olduğundan sonuçlar birebir karşılaştırılamaz.
- Kuralları, kod taramasını ve beklenen yanıtları aynı agent yazdı. Gerçek ekip sorgularında sonuç daha düşük olabilir.
- Puanlar agent'ın kararını ölçer, yazdığı düzeltmenin kalitesini ölçmez. Düzeltmeler gösterilmeden önce kodla denetlenir; öneri yoksa ya da denetimi geçemezse kuralın genel örneği gösterilir. Videodaki sorguda model öneri yazmadığı için üç bulguda da genel örnek görünüyor.

Ham sonuçlar: `eval/results/ozet.json`. Tekrarlamak için: `.venv/Scripts/python -m eval.run --bolum test --mod agent kural`

## Kullanılan araçlar ve nedenleri

| Araç | Neden |
| --- | --- |
| Pydantic AI | Ollama ve Gemini'yi model adıyla değiştirir; Hook ve doğrulanmış çıktı desteği var |
| Pydantic Evals | Test sorgularını aynı koşulda çalıştırıp puanlamak için |
| Ollama, `qwen3.5:4b` | Ücretsiz, SQL bilgisayardan çıkmaz, GPU'suz dizüstünde çalışır |
| `embeddinggemma` | Küçük (622 MB) ve Türkçe metinde anlam araması yapar |
| FastAPI, SQLite | Ayrı sunucu ve derleme adımı gerektirmez |
| Kendi formatlayıcımız | SQLFluff denendi; kısa `WHERE` satırını bölme, `1=1` ekleme ve tablo ile kolon harfini ayırma isteklerini karşılamadı |
| HyperFrames | Video demoyu HTML'den üretir |

## Bilinen sınırlar

- PL/SQL ve Oracle dışındaki lehçeler henüz yok; sonraki aşamada eklenecek.
- İndeks ve veri hacmi bilinmediği için performans bulguları olasılıktır.
- NULL ve tip kontrolleri `data/ornek_sema.json` içindeki tablolarla yapılır. Kendi şemanızı `SCHEMA_FILE` ile gösterebilirsiniz.
- Uygulama tek bilgisayarda kullanım içindir; giriş ve yetki kontrolü yoktur, internete açmayın.

## Testler

```
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m eval.run --bolum gel --mod agent kural
```

## Veri ve güvenlik

Depodaki tablolar, sorgular ve adlar uydurmadır. API anahtarları yalnızca commit edilmeyen `.env` dosyasında durur. SQL içindeki parola ve anahtar benzeri değerler modele gitmeden ve kaydedilmeden önce maskelenir; maskeleme yaygın yazımları tanır, her gizli bilgiyi yakalayacağı garanti değildir.
