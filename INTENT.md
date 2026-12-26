# INTENT: SQLynx, Oracle SQL inceleme ve format agent'ları

> **Durum: ONAYLANDI (26 Aralık 2026).**
> **[Yanıt]** proje sahibinin verdiği yanıtlardır. **[Öneri]** agent'ın önerisidir; proje sahibi 26 Aralık 2026'da tamamını onayladı.

## Problem

- **[Yanıt]** Hatalar geç bulunuyor: yanlış JOIN, NULL ya da performans sorunları test veya canlı ortamda ortaya çıkıyor.
- **[Yanıt]** Herkes farklı yazıyor: ortak format ve isimlendirme standardı yok ya da uygulanmıyor.

## Kimin için

- **[Yanıt]** Kendi ekibim: aynı teknik işi yapan ekip arkadaşlarım ve ben.

## Ne yapmalı

- **[Yanıt]** Tek projede iki farklı agent bulunur: SQL inceleme agent'ı ve SQL formatter agent'ı.
- **[Yanıt]** Oracle SQL üzerinde çalışır.
- **[Yanıt]** Web arayüzünden kullanılır.
- **[Yanıt]** Kural taslağını agent hazırlar, proje sahibi düzeltip onaylar: [rules/oracle-sql.md](rules/oracle-sql.md).
- **[Yanıt]** Formatter kuralları uygulamadan, yazılarak değiştirilebilir. İndent seviyesi ve boyutu seçilebilir (4 boşluk ya da tab gibi).
- **[Yanıt]** Anahtar kelimeler ile tablo ve kolon adları kolayca büyük ya da küçük harfe çevrilebilir.
- **[Yanıt]** `WHERE` içinde iki koşul varsa `WHERE 1=1` kullanılır. **[Öneri]** İkiden fazla koşulda da uygulanır, tek koşulda uygulanmaz.
- **[Öneri]** Yazılan kural kaydedilmeden önce nasıl anlaşıldığı ve örnek SQL üzerindeki etkisi gösterilir. Anlaşılmayan ya da desteklenmeyen kural kaydedilmez, nedeni söylenir.
- **[Öneri]** Ekip tek bir ortak kural seti kullanır; değişiklik geçmişi tutulur ve varsayılana dönülebilir.
- **[Öneri]** İnceleme agent'ı her bulgu için satır, önem derecesi, ihlal edilen kural, gerekçe ve düzeltme önerisi verir.
- **[Öneri]** Formatter agent'ı yalnızca yazımı değiştirir; tek istisna sonucu etkilemeyen `1=1` koşuludur. Sorgunun anlamının değişmediği kodla kontrol edilir; kontrol geçmezse sonuç kullanıcıya uygulanabilir olarak sunulmaz.
- **[Öneri]** Kullanıcı bulguları kabul ya da reddeder; sonraki incelemeler bu geri bildirimi dikkate alır.

## Aşamalar

1. **[Yanıt]** 28 Aralık teslimi: Oracle SQL. **[Öneri]** Kapsamı: SELECT, INSERT, UPDATE, DELETE ve MERGE.
2. **[Yanıt]** Teslimden sonra: PL/SQL paket ve prosedürleri.
3. **[Yanıt]** Teslimden sonra: Oracle dışındaki lehçeler.

## Kapsam dışı

- **[Öneri]** Veritabanına bağlanmak ya da SQL çalıştırmak. Bu nedenle gerçek çalışma planı (execution plan) da incelenmez; performans bulguları yalnızca sorgu metnine dayanır.
- **[Öneri]** Gerçek şirket ya da müşteri SQL'i. Depoda ve testlerde yalnızca uydurma örnekler bulunur.

## İşe yaradığını nasıl ölçeceğiz

Hatalar bilerek eklenmiş ve hatasız uydurma Oracle sorgularından oluşan puanlı bir test seti kullanılır. **[Öneri]** hedefler:

| Ölçüt | Ne anlatır | Hedef |
| --- | --- | --- |
| Yakalama oranı (recall) | Eklenen hataların kaçı bulundu | en az %80 |
| İsabet (precision) | Bulguların kaçı gerçek | en az %70 |
| Anlam koruma | Sunulan formatlı sorguların kaçında anlam aynı kaldı | %100 |
| Format uyumu | Çıktıların kaçı format kurallarını geçti | en az %95 |
| Kural anlama | Yazılan kural değişikliklerinin kaçı doğru ayara çevrildi | en az %90 |
| Süre | Bir sorgunun incelenme süresi | ilk ölçüm: ortanca 23,1 sn (26 Aralık 2026); hedef konmadı |

## Model tercihi

- **[Yanıt]** Yerel Ollama ile başlanır. Hız ya da kalite beğenilmezse, geçiş zahmetli olmayacaksa Google AI Studio'ya geçilir.
- **[Öneri]** Karar, iki seçeneğin aynı test setindeki sonuçlarına bakılarak verilir.

## Onay

- [x] Proje sahibi onayladı (tarih: 26 Aralık 2026)
