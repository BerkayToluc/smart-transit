// node --experimental-strip-types --test lib/*.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { grupla, yolculukDuyurusu } from "./duyuru.ts";
import type { Duyuru, Etap, Yolculuk } from "./plan.ts";

const yer = { name: "A", lat: 41, lng: 29, time: "2026-12-04T20:00:00+03:00" };
const etap = (alerts?: Duyuru[]): Etap => ({ type: "transit", mode: "bus", from: yer, to: yer, num_stops: 3, duration: 600, polyline: [], alerts });
const yolculuk = (...e: Etap[]): Yolculuk => ({ departure_time: "", arrival_time: "", total_duration: 0, transfers: 0, walk_distance: 0, legs: e });
const hat: Duyuru = { kind: "line", message: "Güzergah değişikliği" };
const iptal: Duyuru = { kind: "trip", message: "20:10 seferi iptal", stop: "TEPEÜSTÜ", time: "20:10", trip_match: true };
const diger: Duyuru = { kind: "trip", message: "başka sefer", trip_match: false };

test("grupla: eşleşen iptal, hat duyurusu ve başka seferler ayrılır", () => {
  const g = grupla([hat, iptal, diger, diger]);
  assert.deepEqual([g.eslesen.length, g.hat.length, g.digerSefer.length], [1, 1, 2]);
  assert.deepEqual(grupla(undefined), { eslesen: [], hat: [], digerSefer: [] });
});

test("yolculukDuyurusu: seviye ve sayı", () => {
  assert.deepEqual(yolculukDuyurusu(yolculuk(etap())), { seviye: null, sayi: 0 });
  assert.deepEqual(yolculukDuyurusu(yolculuk(etap([hat]))), { seviye: "duyuru", sayi: 1 });
  assert.deepEqual(yolculukDuyurusu(yolculuk(etap([diger]))), { seviye: null, sayi: 0 });                // yalnızca başka sefer: rozet yok ("0 duyuru" görünmesin)
  assert.deepEqual(yolculukDuyurusu(yolculuk(etap([hat]), etap([iptal, hat]))), { seviye: "iptal", sayi: 3 }); // iki etap: en kötüsü, toplam
});
