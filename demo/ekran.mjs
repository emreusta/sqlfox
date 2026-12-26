// Çalışan uygulamada gezinip video için ekran görüntüleri alır: node ekran.mjs (yalnızca son ekran: node ekran.mjs izler)
import puppeteer from "puppeteer-core";
const URL = process.env.UYGULAMA || "http://localhost:8000";
const tarayici = await puppeteer.launch({executablePath: process.env.CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe", headless: true, args: ["--lang=tr"]});
const s = await tarayici.newPage();
await s.emulateMediaFeatures([{name: "prefers-color-scheme", value: "light"}]);
await s.setViewport({width: 1440, height: 810, deviceScaleFactor: 2});
const cek = ad => s.screenshot({path: `assets/${ad}.png`});
const git = p => s.click(`[data-page=${p}]`);
const bekle = ms => new Promise(r => setTimeout(r, ms));
await s.goto(URL, {waitUntil: "networkidle0"});
if (process.argv[2] !== "izler") {
await s.select("#ornekler", "LEFT JOIN ve DISTINCT");
await cek("1-girdi");
await s.click("#calistir");
await s.waitForFunction(() => /değerlendirdi|vermedi|gerekmedi/.test(document.querySelector("#agentDurum").textContent), {timeout: 240000});
await cek("2-format");
await s.evaluate(() => document.querySelector("#bulguAlani").scrollIntoView());
await bekle(300); await cek("3-bulgu");
await s.evaluate(() => scrollTo(0, 0));
await git("kurallar"); await bekle(900); await cek("4-kurallar");
await s.evaluate(() => { const g = document.querySelectorAll("#kuralListe input")[3]; g.value = "Her kolon ayrı satırda, virgül satır sonunda olsun"; g.dispatchEvent(new Event("input")); g.scrollIntoView({block: "center"}); });
await s.evaluate(() => document.querySelectorAll("#kuralListe form")[3].requestSubmit());
await s.waitForFunction(() => !document.querySelector("#taslak").hidden, {timeout: 240000});
await bekle(700); await s.evaluate(() => document.querySelectorAll("#kuralListe input")[3].scrollIntoView({block: "center"})); await bekle(500);
await cek("5-yorum");
await s.click("#vazgec"); await s.evaluate(() => scrollTo(0, 0));
await git("olcum"); await bekle(900); await cek("6-olcum");
}
await git("izler"); await bekle(900);
await s.evaluate(() => document.querySelector("#izIcerik details").open = true); await bekle(300); await cek("7-izler");
await tarayici.close();
