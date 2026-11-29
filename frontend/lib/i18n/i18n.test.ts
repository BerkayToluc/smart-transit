// node --experimental-strip-types --test lib/*.test.ts lib/i18n/*.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { birimler, dilCoz, DILLER, konumumMu, ondalik } from "./dil.ts";
import { en } from "./en.ts";
import { tr } from "./tr.ts";
import { mesafeMetni, sureMetni, sureParcalari } from "../format.ts";

/** Yaprak yolları: dize ya da işlev. Her iki dilde aynı yollar ve aynı türde yapraklar olmalı. */
function yapraklar(o: unknown, yol = ""): Record<string, string> {
  const sonuc: Record<string, string> = {};
  if (o && typeof o === "object") {
    for (const [k, v] of Object.entries(o)) {
      const y = yol ? `${yol}.${k}` : k;
      if (typeof v === "string") sonuc[y] = "string";
      else if (typeof v === "function") sonuc[y] = `function/${v.length}`;
      else Object.assign(sonuc, yapraklar(v, y));
    }
  }
  return sonuc;
}

test("tr ve en aynı anahtarlara ve aynı işlev imzalarına sahip", () => {
  assert.deepEqual(yapraklar(en), yapraklar(tr));
  assert.ok(Object.keys(yapraklar(tr)).length > 150, "katalog beklenenden küçük");
});

test("her dilde dolu metinler var (giris1 gibi bilerek boş olanlar hariç)", () => {
  const bosOlabilir = new Set(["yaklasan.giris1"]);
  for (const [ad, d] of [["tr", tr], ["en", en]] as const) {
    const bos = Object.entries(yapraklar(d)).filter(([y, t]) => t === "string" && !bosOlabilir.has(y));
    for (const [y] of bos) {
      const parcalar = y.split(".");
      let v: unknown = d;
      for (const p of parcalar) v = (v as Record<string, unknown>)[p];
      assert.ok(typeof v === "string" && v.trim() !== "", `${ad}.${y} boş`);
    }
  }
});

test("İngilizce metinler Türkçeyle aynı değil (çevrilmemiş sızıntı)", () => {
  const ayniKalabilir = new Set(["dil.tr", "dil.en", "mod.metro.ad", "mod.metro.kisa", "mod.rail.kisa"]);
  const t = yapraklar(tr);
  for (const y of Object.keys(t)) {
    if (t[y] !== "string" || ayniKalabilir.has(y)) continue;
    const al = (d: unknown) => y.split(".").reduce((v, p) => (v as Record<string, unknown>)[p], d);
    assert.notEqual(al(en), al(tr), `${y} İngilizcede çevrilmemiş`);
  }
});

test("dilCoz: geçersiz ya da boş seçim Türkçe", () => {
  assert.equal(dilCoz("en"), "en");
  assert.equal(dilCoz("tr"), "tr");
  assert.equal(dilCoz("de"), "tr");
  assert.equal(dilCoz(null), "tr");
  assert.equal(dilCoz(undefined), "tr");
  assert.deepEqual([...DILLER], ["tr", "en"]);
});

test("konumumMu: iki dildeki ad da tanınır", () => {
  assert.ok(konumumMu("Konumum"));
  assert.ok(konumumMu(" My location "));
  assert.ok(!konumumMu("Taksim"));
});

test("süre ve mesafe biçimleri dile göre", () => {
  assert.equal(sureMetni(2520), "42 dk");
  assert.equal(sureMetni(2520, "en"), "42 min");
  assert.equal(sureMetni(3654, "en"), "1 h 1 min");
  assert.equal(sureMetni(3600, "tr"), "1 sa");
  assert.deepEqual(sureParcalari(3654, "en"), [{ n: 1, birim: "h" }, { n: 1, birim: "min" }]);
  assert.equal(mesafeMetni(1234), "1,2 km");
  assert.equal(mesafeMetni(1234, "en"), "1.2 km");
  assert.equal(mesafeMetni(310, "en"), "310 m");
  assert.equal(ondalik(0.55, 1, "en"), "0.6");
  assert.equal(birimler("en").dk, "min");
});

test("işlevli metinler: çoğul ve değişken yerleşimi", () => {
  assert.equal(en.secenek.aktarma(1), "1 transfer");
  assert.equal(en.secenek.aktarma(2), "2 transfers");
  assert.equal(tr.secenek.aktarma(2), "2 aktarma");
  assert.match(tr.secenek.canli.yaklasir("401", "Pangaltı", 2, 1), /Pangaltı durağına yaklaşık 2 dk sonra gelir; 1 dk beklersiniz/);
  assert.equal(en.secenek.canli.yaklasir("401", "Pangaltı", 2, 0), "401 reaches Pangaltı in about 2 min");
  assert.match(tr.secenek.canli.kacirildi("401", 2, 5, "19:41"), /o araç geçmiş olur/);
});
