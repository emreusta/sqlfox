# Oracle SQL kuralları

> **Durum: ONAYLANDI (26 Aralık 2026).**
> Yaygın Oracle uygulamalarından derlendi; herhangi bir ekibin iç standardı değildir. Örneklerdeki adlar uydurmadır.

Önem: **Yüksek** yanlış sonuç ya da veri kaybı doğurabilir · **Orta** performans ya da bakım sorunu doğurabilir · **Düşük** okunabilirlik.

## Format (formatter agent'ı)

Aşağıdakiler **varsayılan** kurallardır. "Değişir" yazanlar uygulamadan düzenlenebilir; "Sabit" olanlar SQL'in bozulmaması içindir.

| Kod | Varsayılan kural | Düzenleme |
| --- | --- | --- |
| F01 | Anahtar kelimeler ve fonksiyonlar büyük harf: `SELECT`, `NVL` | Değişir: büyük, küçük |
| F02 | Tırnaksız tablo ve kolon adları küçük harf | Değişir: tablo ve kolon için ayrı ayrı büyük, küçük |
| F03 | Bir girinti seviyesi 4 boşluk | Değişir: boşluk sayısı ya da tab |
| F04 | Her kolon ayrı satırda, virgül satır başında | Değişir |
| F05 | `SELECT`, `FROM`, `WHERE`, `GROUP BY`, `ORDER BY` yeni satırda başlar | Değişir |
| F06 | Her `JOIN` yeni satırda; `AND` ve `OR` satır başında ve bir seviye indentli | Değişir: konum ve girinti seviyesi |
| F07 | Kolon takma adında `AS` yazılır | Değişir |
| F08 | Satır en fazla 120 karakter | Değişir |
| F09 | Yorumlar ve optimizer hint'leri (`/*+ ... */`) korunur | Sabit |
| F10 | Çift tırnaklı adlara ve metin değerlerine dokunulmaz | Sabit |
| F11 | Tablo takma adında `AS` yazılmaz (Oracle kabul etmez) | Sabit |
| F12 | `WHERE` içinde iki ya da daha fazla koşul varsa `WHERE 1=1` yazılır, her koşul `AND` ile alt satıra iner | Değişir: açık, kapalı |

**F12 ayrıntıları**
- Tek koşulda eklenmez: `WHERE sip.durum = 'ACIK'`. `1=1` zaten varsa tekrar eklenmez.
- En üst seviyede `OR` varsa koşulların tamamı paranteze alınır: `WHERE 1=1 AND (a = 1 OR b = 2)`. Parantezsiz yazılırsa sorgunun sonucu değişir.
- `UPDATE` ve `DELETE` içinde yalnızca `WHERE 1=1` varsa D05 bunu koşulsuz sayar.

### Kuralları uygulamadan değiştirme

Kullanıcı kuralın metnini düzenler. Sık değişen ayarlar yazmadan, tek tıkla da seçilir:

- Harf: anahtar kelimeler, tablo adları ve kolon adları için ayrı ayrı büyük ya da küçük
- Girinti: tür (boşluk ya da tab), boyut ve seviye
- `WHERE 1=1`: açık ya da kapalı

Yazarak değiştirme örnekleri:

| Kod | Önceki metin | Kullanıcının yazdığı |
| --- | --- | --- |
| F06 | Her `JOIN` yeni satırda; `AND` ve `OR` satır başında | Her `JOIN` yeni satırda; `AND` ve `OR` bir seviye indentli |
| F04 | Her kolon ayrı satırda, virgül satır sonunda | Her kolon ayrı satırda, virgül satır başında |

Bu iki örnek ve `WHERE 1=1`, varsayılan kurallara da işlendi. Varsayılanlarla beklenen çıktı:

```sql
SELECT
    sip.siparis_no
    , mus.musteri_adi
FROM siparis sip
JOIN musteri mus
    ON sip.musteri_no = mus.musteri_no
WHERE 1=1
    AND sip.durum = 'ACIK'
    AND sip.tutar > 100
```

## İsimlendirme (inceleme agent'ı yalnızca önerir)

| Kod | Kural | Önem |
| --- | --- | --- |
| N01 | Tablo takma adı anlamlı olur: `siparis` için `sip`; `a`, `b`, `t1` değil | Düşük |
| N02 | Birden fazla tablo varsa her kolon takma adla yazılır | Orta |
| N03 | Hesaplanan kolonlara takma ad verilir | Düşük |

## Doğruluk (inceleme agent'ı)

| Kod | Yakalanacak durum | Önem |
| --- | --- | --- |
| D01 | JOIN koşulu eksik, istenmeyen kartezyen çarpım oluşuyor | Yüksek |
| D02 | `= NULL` ya da `<> NULL` kullanılmış; `IS NULL` / `IS NOT NULL` olmalı | Yüksek |
| D03 | `NOT IN` alt sorgusu NULL döndürebiliyor; bu durumda hiç satır gelmez, `NOT EXISTS` önerilir | Yüksek |
| D04 | `LEFT JOIN` yapılan tablonun kolonu `WHERE` içinde filtrelenmiş, JOIN fiilen `INNER` olmuş | Yüksek |
| D05 | `UPDATE` ya da `DELETE` içinde `WHERE` yok ya da yalnızca `1=1` var | Yüksek |
| D06 | `AND` ile `OR` parantezsiz karıştırılmış | Yüksek |
| D07 | `ROWNUM` ile `ORDER BY` aynı seviyede; satırlar sıralamadan önce kesilir | Yüksek |
| D08 | Tarih, metinle karşılaştırılmış ya da `TO_DATE` format maskesi olmadan kullanılmış | Yüksek |
| D09 | Boş metinle karşılaştırma (`= ''`); Oracle boş metni NULL sayar | Yüksek |
| D10 | `INSERT` içinde kolon listesi yok | Orta |
| D11 | Tekrarlar, nedeni açıklanmadan `DISTINCT` ile gizlenmiş | Orta |

## Performans (inceleme agent'ı)

Bulgular yalnızca sorgu metnine dayanır; indeks ve veri hacmi bilinmediği için "olası" diye sunulur.

| Kod | Yakalanacak durum | Önem |
| --- | --- | --- |
| P01 | `WHERE` içinde kolona fonksiyon uygulanmış: `TRUNC(tarih) = ...` yerine tarih aralığı | Orta |
| P02 | `SELECT *` kullanılmış | Orta |
| P03 | `LIKE '%...'` ile başlayan arama | Orta |
| P04 | Tekrar etmesi mümkün olmayan kümelerde `UNION`; `UNION ALL` yeterli olabilir | Orta |
| P05 | `SELECT` listesinde satır başına çalışan alt sorgu | Orta |
| P06 | Kolonda örtük tip dönüşümü: metin kolonu sayıyla karşılaştırılmış | Orta |

## Sürdürülebilirlik (inceleme agent'ı)

| Kod | Yakalanacak durum | Önem |
| --- | --- | --- |
| S01 | Eski `(+)` dış birleştirme ya da virgüllü JOIN; ANSI JOIN önerilir | Orta |
| S02 | `ORDER BY 1, 2` gibi sıra numarasıyla sıralama | Düşük |
| S03 | Üçten fazla iç içe alt sorgu; `WITH` önerilir | Düşük |
