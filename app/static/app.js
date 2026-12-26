const $ = s => document.querySelector(s);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k != null)); return e; };
const api = async (url, body, method) => {
  const r = await fetch(url, body ? {method: method || "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : undefined);
  if (!r.ok) { const d = await r.json().catch(() => ({})); throw new Error(typeof d.detail === "string" ? d.detail : "İstek geçersiz. Metnin uzunluğunu kontrol edin."); }
  return r;
};
let zaman;
const bildir = m => { const b = $("#bildirim"); b.textContent = m; b.hidden = false; clearTimeout(zaman); zaman = setTimeout(() => b.hidden = true, 6000); };
const saniye = n => (n ?? 0).toLocaleString("tr-TR", {maximumFractionDigits: 1}) + " sn";
const yuzde = n => "%" + (n * 100).toLocaleString("tr-TR", {maximumFractionDigits: 0});

// --- SQL renklendirme
const ANAHTAR = new Set("select from where and or not in is null join left right full inner outer cross on group by order having union all insert into values update set delete merge using when matched then else end case as with distinct exists between like desc asc fetch first rows row only connect start prior over partition date".split(" "));
function boya(hedef, sql) {
  hedef.classList.remove("bos"); hedef.replaceChildren();
  for (const m of sql.matchAll(/(--[^\n]*|\/\*[\s\S]*?\*\/)|('(?:[^']|'')*')|([\p{L}_][\p{L}\d_$#]*)|([^])/gu)) {
    const sinif = m[1] ? "y" : m[2] ? "s" : m[3] && ANAHTAR.has(m[3].toLowerCase()) ? "k" : "";
    hedef.append(sinif ? el("span", {className: sinif, textContent: m[0]}) : m[0]);
  }
}

// --- sayfalar
const yukle = {kurallar: ayarYukle, olcum: olcumYukle, izler: izYukle};
document.querySelectorAll("nav button").forEach(b => b.onclick = () => {
  document.querySelectorAll("nav button").forEach(x => x.setAttribute("aria-selected", x === b));
  document.querySelectorAll("main > section").forEach(s => s.hidden = s.id !== b.dataset.page);
  yukle[b.dataset.page]?.().catch(e => bildir(e.message));
});

// --- inceleme
const ORNEK = {
  "LEFT JOIN ve DISTINCT": "select distinct mus.musteri_adi musteri\nfrom musteri mus left join siparis sip on sip.musteri_no = mus.musteri_no\nwhere sip.durum = 'ACIK' and sip.tutar > 100",
  "NOT IN ve NULL": "select mus.musteri_adi musteri, mus.sehir from musteri mus\nwhere mus.musteri_no not in (select sip.musteri_no from siparis sip where sip.tutar > 1000)\nand mus.vergi_no = null",
  "Eski JOIN ve tarih": "select a.urun_adi, sum(b.miktar) from urun a, siparis_kalem b, siparis c\nwhere a.urun_no = b.urun_no and b.siparis_no = c.siparis_no\nand c.siparis_tarihi > '01.01.2026' or a.satista = 1\ngroup by a.urun_adi order by 2 desc",
  "Koşulsuz DELETE": "delete from siparis where 1=1",
};
Object.keys(ORNEK).forEach(k => $("#ornekler").append(el("option", {value: k, textContent: k})));
const satirla = () => { $("#satirlar").textContent = $("#sql").value.split("\n").map((_, i) => i + 1).join("\n"); };
$("#ornekler").onchange = e => { if (e.target.value) { $("#sql").value = ORNEK[e.target.value]; satirla(); } };
$("#sql").oninput = satirla;
$("#sql").onscroll = () => $("#satirlar").scrollTop = $("#sql").scrollTop;

async function formatla() {
  const r = await (await api("/api/format", {sql: $("#sql").value})).json();
  const a = $("#anlam");
  a.textContent = r.gecti ? "✓ " + r.aciklama : "✕ Sonuç gösterilmedi. " + r.aciklama;
  a.classList.toggle("kotu", !r.gecti);
  $("#kopyala").hidden = !r.gecti;
  if (r.gecti) boya($("#sonuc"), r.sql); else { $("#sonuc").textContent = "Anlam kontrolü geçilmedi."; $("#sonuc").classList.add("bos"); }
}
$("#kopyala").onclick = async () => { await navigator.clipboard.writeText($("#sonuc").textContent); bildir("Kopyalandı"); };
$("#yalnizFormat").onclick = () => $("#sql").value.trim() ? formatla().catch(e => bildir(e.message)) : bildir("Önce SQL yazın ya da örnek seçin");

function bulguKarti(b, son) {
  const bekle = b.durum === "aday" && !son;
  const oy = el("div", {className: "oy"});
  if (!bekle) [["kabul", "Kabul"], ["ret", "Reddet"]].forEach(([k, ad]) => {
    const d = el("button", {textContent: ad, ariaPressed: "false"});
    d.onclick = async () => {
      try {
        await api("/api/geri-bildirim", {kod: b.kod, alinti: b.alinti, karar: k});
        oy.querySelectorAll("button").forEach(x => x.ariaPressed = String(x === d));
        bildir("Karar kaydedildi; benzer sorgularda dikkate alınacak");
      } catch (e) { bildir(e.message); }
    };
    oy.append(d);
  });
  const kaynak = bekle ? "agent değerlendiriyor" : b.kaynak === "agent" ? "agent kararı" : b.durum === "aday" ? "agent değerlendiremedi" : "kod taraması";
  return el("li", {className: "bulgu"},
    el("div", {className: "onem " + b.onem}, b.onem, el("small", {textContent: `satır ${b.satir}`})),
    el("div", {}, el("h3", {}, b.baslik, el("small", {textContent: `${b.kod}, ${kaynak}`})),
      el("code", {textContent: b.alinti}), el("p", {textContent: b.gerekce, className: bekle ? "bekliyor" : ""}),
      b.durum !== "elendi" && !bekle && b.oneri ? el("small", {className: "bekliyor", textContent: b.oneri_ornek ? "Örnek düzeltme (başka bir sorgudan)" : "Önerilen düzeltme"}) : null,
      b.durum !== "elendi" && !bekle && b.oneri ? el("code", {className: "duzelt", textContent: b.oneri}) : null), oy);
}
function bulgulariGoster(e) {
  const son = e.tur === "son", kalan = e.bulgular.filter(b => b.durum !== "elendi"), elenen = e.bulgular.filter(b => b.durum === "elendi");
  $("#bulguAlani").hidden = false;
  $("#bulguBaslik").textContent = `Bulgular (${kalan.length})`;
  $("#bulgular").replaceChildren(...(kalan.length ? kalan.map(b => bulguKarti(b, son)) : [el("li", {className: "temiz", textContent: "Kurallara aykırı bir durum bulunmadı."})]));
  $("#elenenler").hidden = !elenen.length;
  $("#elenenler summary").textContent = `Agent'ın sorun saymadığı adaylar (${elenen.length})`;
  $("#elenenler ol").replaceChildren(...elenen.map(b => bulguKarti(b, son)));
}
$("#calistir").onclick = async () => {
  if (!$("#sql").value.trim()) return bildir("Önce SQL yazın ya da örnek seçin");
  const d = $("#calistir"); d.disabled = true; let sayac;
  try {
    await formatla();
    const r = await api("/api/incele", {sql: $("#sql").value});
    const oku = r.body.pipeThrough(new TextDecoderStream()).getReader(); let tampon = "";
    for (;;) {
      const {value, done} = await oku.read(); if (done) break;
      tampon += value; const s = tampon.split("\n"); tampon = s.pop();
      for (const x of s.filter(Boolean)) {
        const e = JSON.parse(x); bulgulariGoster(e);
        const n = e.bulgular.filter(b => b.durum === "aday").length;
        if (e.tur === "kod" && n) { const t0 = Date.now(); const yaz = () => $("#agentDurum").textContent = `Agent ${n} adayı değerlendiriyor (${Math.round((Date.now() - t0) / 1000)} sn)`; yaz(); sayac = setInterval(yaz, 1000); }
        if (e.tur === "son") { clearInterval(sayac); $("#agentDurum").textContent = {tamam: `Agent ${saniye(e.sure)} içinde değerlendirdi`, gerekmedi: "Agent değerlendirmesi gerekmedi", hata: "Agent yanıt vermedi; adayları siz değerlendirin"}[e.agent]; }
      }
    }
  } catch (e) { bildir(e.message); } finally { clearInterval(sayac); d.disabled = false; }
};

// --- format kuralları
let ayar, taslak;
const HIZLI = [["keyword_case", "Anahtar kelimeler", [["upper", "BÜYÜK"], ["lower", "küçük"]]], ["table_case", "Tablo adları", [["upper", "BÜYÜK"], ["lower", "küçük"]]],
  ["column_case", "Kolon adları", [["upper", "BÜYÜK"], ["lower", "küçük"]]], ["indent_type", "Girinti türü", [["space", "Boşluk"], ["tab", "Tab"]]],
  ["indent_size", "Girinti boyutu", [[2, "2"], [3, "3"], [4, "4"], [8, "8"]]], ["andor_indent", "AND / OR girinti seviyesi", [[0, "0"], [1, "1"], [2, "2"]]],
  ["comma_position", "Virgül", [["leading", "Satır başı"], ["trailing", "Satır sonu"]]], ["where_1_1", "WHERE 1=1", [[true, "Açık"], [false, "Kapalı"]]]];
async function kaydet(ayarlar, istek) { goster(await (await api("/api/ayar", {ayarlar, istek}, "PUT")).json()); gecmisYukle(); }
function goster(v) {
  ayar = v.ayarlar; taslak = null; $("#taslak").hidden = true; boya($("#ornek"), v.ornek);
  $("#hizli").replaceChildren(...HIZLI.map(([k, ad, sec]) => el("div", {className: "ayar"}, el("span", {textContent: ad}),
    el("div", {className: "secim", role: "group", ariaLabel: ad}, ...sec.map(([d, t]) => {
      const b = el("button", {textContent: t, ariaPressed: String(ayar[k] === d), disabled: k === "indent_size" && ayar.indent_type === "tab"});
      b.onclick = () => kaydet({...ayar, [k]: d}, `${ad}: ${t}`).catch(e => bildir(e.message)); return b;
    })))));
  $("#kuralListe").replaceChildren(...Object.entries(v.kurallar).map(([kod, metin]) => {
    const g = el("input", {value: metin, maxLength: 300, ariaLabel: `${kod} kuralı`}), d = el("button", {textContent: "Uygula", disabled: true});
    g.oninput = () => d.disabled = g.value.trim() === metin || g.value.trim().length < 3;
    const f = el("form", {}, g, d);
    f.onsubmit = async e => {
      e.preventDefault(); if (d.disabled) return; d.disabled = g.disabled = true; d.textContent = "Agent okuyor";
      try { taslakGoster(await (await api("/api/kural/yorumla", {metin: g.value.trim(), kod})).json(), g.value.trim()); }
      catch (x) { bildir(x.message); } finally { d.textContent = "Uygula"; d.disabled = g.disabled = false; }
    };
    return el("li", {}, f);
  }), ...Object.values(v.sabit).map(m => el("li", {}, el("div", {className: "sabit"}, el("span", {textContent: m}), el("span", {textContent: "Sabit"})))));
}
function taslakGoster(v, istek) {
  const degisti = Object.keys(v.degisen).length > 0, uygun = v.anlasildi && degisti;
  $("#taslak").hidden = false; $("#taslak").classList.toggle("kotu", !uygun); $("#kaydet").hidden = !uygun;
  const satir = Object.entries(v.kurallar).filter(([k]) => v.kurallar[k] !== eskiKural[k]).map(([, m]) => "• " + m).join("\n");
  $("#taslak p").textContent = uygun ? `Şöyle anladım:\n${satir}` : v.anlasildi ? "Bu kural zaten geçerli; değişiklik yok." : `Bu kural uygulanamıyor. ${v.aciklama}`;
  if (uygun) { taslak = {ayarlar: v.ayarlar, istek}; boya($("#ornek"), v.ornek); }
  $("#taslak").scrollIntoView({block: "nearest", behavior: "smooth"});
}
let eskiKural = {};
async function ayarYukle() { const v = await (await api("/api/ayar")).json(); eskiKural = v.kurallar; goster(v); gecmisYukle(); }
$("#kaydet").onclick = async () => { try { await kaydet(taslak.ayarlar, taslak.istek); await ayarYukle(); bildir("Kural kaydedildi"); } catch (e) { bildir(e.message); } };
$("#vazgec").onclick = () => ayarYukle();
$("#varsayilan").onclick = () => kaydet({}, "Varsayılana dönüldü").then(ayarYukle).catch(e => bildir(e.message));
async function gecmisYukle() {
  const g = await (await api("/api/ayar/gecmis")).json();
  eskiKural = (await (await api("/api/ayar")).json()).kurallar;
  $("#gecmis").replaceChildren(...(g.length ? g.map(x => el("li", {}, el("b", {textContent: x.istek}), ` ${x.zaman.replace("T", " ").slice(0, 16)}`)) : [el("li", {textContent: "Henüz değişiklik yok; varsayılan kurallar geçerli."})]));
}

// --- ölçüm
const MOD = {kod: "Yalnızca kod (adayların hepsi kabul)", agent: "Kod ve agent", araclar: "Kod ve araç çağıran agent", baglamsiz: "Kod ve agent, kural ve tablo bilgisi olmadan", yalniz_model: "Yalnızca model, kod taraması olmadan"};
const kart = (ad, deger, alt) => el("div", {className: "kart"}, el("span", {textContent: ad}), el("strong", {textContent: deger}), el("small", {textContent: alt}));
const tablo = (bas, satir) => el("div", {className: "tablo"}, el("table", {}, el("thead", {}, el("tr", {}, ...bas.map(([b, s]) => el("th", {textContent: b, className: s ? "sayi" : ""})))),
  el("tbody", {}, ...satir.map(r => el("tr", {}, ...r.map((h, i) => el("td", {textContent: h, className: bas[i][1] ? "sayi" : ""})))))));
async function olcumYukle() {
  const v = await (await api("/api/olcum")).json(), k = $("#olcumIcerik"); k.replaceChildren();
  if (!Object.values(v).some(b => b.test)) return k.append(el("p", {textContent: "Henüz ölçüm yok. Çalıştırmak için: python -m eval.run --bolum test --kaydet"}));
  for (const [model, bolumler] of Object.entries(v)) {
    const t = bolumler.test, ilk = bolumler.test1; if (!t) continue;
    const a = t.agent, f = t.format, r = t.kural;
    k.append(el("h2", {textContent: `Test sonuçları: ${model}`}), el("p", {className: "ipucu", textContent: "Uydurma sorgular ve elle yazılmış beklenen bulgular. Bu sorgular geliştirme sırasında ayar için kullanılmadı."}));
    k.append(el("div", {className: "kartlar"},
      a && kart("Yakalama", yuzde(a.yakalama), `${a.dogru + a.eksik} hatadan ${a.dogru} bulundu; hedef %80`),
      a && kart("İsabet", yuzde(a.isabet), `${a.dogru + a.fazla} bulgudan ${a.dogru} gerçek; hedef %70`),
      f && kart("Anlam koruma", yuzde(f.anlam_koruma), `${f.cikti} formatlı çıktı; hedef %100`),
      f && kart("Format uyumu", yuzde(f.format_uyumu), "hedef %95"),
      r && kart("Kural anlama", yuzde(r.oran), `${r.kural} cümleden ${r.dogru} doğru; hedef %90`),
      a && kart("Agent süresi", saniye(a.ortanca_sure), "ortanca; yalnızca aday varsa")));
    const modlar = Object.keys(MOD).filter(m => t[m]);
    k.append(el("div", {className: "panel"}, el("h2", {textContent: "Karşılaştırma"}), tablo([["Yöntem"], ["Yakalama", 1], ["İsabet", 1], ["Tam doğru sorgu", 1], ["Ortanca süre", 1]],
      modlar.map(m => [MOD[m], yuzde(t[m].yakalama), yuzde(t[m].isabet), `${t[m].tam_dogru_sorgu} / ${t[m].sorgu}`, t[m].ortanca_sure ? saniye(t[m].ortanca_sure) : "anında"]))));
    if (ilk?.agent && a) k.append(el("div", {className: "panel"}, el("h2", {textContent: "İlk ölçüm ve düzeltme sonrası"}),
      el("p", {className: "ipucu", textContent: "İlk ölçümdeki hatalar görülünce iki kural koda taşındı ve yönerge düzeltildi. İkinci ölçüm yeni yazılmış, görülmemiş sorgularla yapıldı; soru setleri aynı değildir."}),
      tablo([["Ölçüm"], ["Yakalama", 1], ["İsabet", 1], ["Tam doğru sorgu", 1], ["Kural anlama", 1]], [["İlk", ilk], ["Sonraki", t]].map(([ad, x]) => [ad, yuzde(x.agent.yakalama), yuzde(x.agent.isabet), `${x.agent.tam_dogru_sorgu} / ${x.agent.sorgu}`, x.kural ? yuzde(x.kural.oran) : ""]))));
    if (a) { const y = a.detay.filter(d => d.beklenen.join() !== d.bulunan.join());
      k.append(el("div", {className: "panel"}, el("h2", {textContent: `Yanlış sonuç verilen sorgular (${y.length})`}), y.length ? tablo([["Sorgu"], ["Beklenen"], ["Bulunan"]], y.map(d => [d.sql, d.beklenen.join(", ") || "sorun yok", d.bulunan.join(", ") || "sorun yok"])) : el("p", {textContent: "Yok."}))); }
  }
}

// --- izler
const TUR = {kod: "Kod", model: "Model", arac: "Araç", hook: "Hook", hata: "Hata"};
async function izYukle() {
  const v = await (await api("/api/izler")).json(), g = v.geri_bildirim;
  $("#izIcerik").replaceChildren(el("h2", {textContent: "Son çalışmalar"}), el("p", {className: "ipucu", textContent: `Hafızadaki ekip kararı: ${g.kabul || 0} kabul, ${g.ret || 0} ret.`}),
    ...(v.calismalar.length ? v.calismalar.map(c => el("details", {className: "panel"},
      el("summary", {textContent: `${c.zaman.replace("T", " ")}, ${saniye(c.sure)}, ${c.istek} model isteği, ${c.giris + c.cikis} token${c.arac ? `, ${c.arac} araç` : ""}${c.hook ? `, ${c.hook} hook müdahalesi` : ""}${c.hata ? ", hata" : ""}`}),
      tablo([["Adım"], ["Ad"], ["Süre", 1], ["Giriş token", 1], ["Çıkış token", 1], ["Ayrıntı"]], c.adimlar.map(a => [TUR[a.tur] || a.tur, a.ad, saniye(a.sure), a.giris, a.cikis, a.detay])))) : [el("p", {textContent: "Henüz çalışma yok."})]));
}

api("/api/durum").then(r => r.json()).then(d => { $("#durum").textContent = d.hazir ? `${d.model.replace(/^\w+:/, "")}, ${d.yerel ? "bu bilgisayarda" : "bulutta; SQL sağlayıcıya gönderilir"}` : `Agent kapalı: ${d.not}`; $("#durum").classList.toggle("kotu", !d.hazir); });
