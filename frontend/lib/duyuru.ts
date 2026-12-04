// İETT hat duyurularının (#28) arayüz mantığı: saf işlevler (React'siz), node testiyle sınanır.
import type { Duyuru, Yolculuk } from "./plan.ts";

/** iptal: bu yolculuğun seferi için iptal duyurusu eşleşti; duyuru: yalnızca hat duyurusu / başka seferlerin iptali. */
export type DuyuruSeviyesi = "iptal" | "duyuru";

export interface DuyuruGruplari {
  eslesen: Duyuru[]; // bu etabın seferinin iptali
  hat: Duyuru[]; // günlük güzergah/durak duyuruları
  digerSefer: Duyuru[]; // başka seferlerin iptali (bilgi)
}

export function grupla(alerts: Duyuru[] | undefined): DuyuruGruplari {
  const g: DuyuruGruplari = { eslesen: [], hat: [], digerSefer: [] };
  for (const d of alerts ?? []) {
    if (d.kind === "line") g.hat.push(d);
    else if (d.trip_match) g.eslesen.push(d);
    else g.digerSefer.push(d);
  }
  return g;
}

/** Bir yolculuk için rozet: seviye (en kötüsü) ve gösterilecek duyuru sayısı (eşleşen iptal + hat duyuruları). Yalnızca başka seferlerin iptali varsa rozet yok (kullanıcıyı ilgilendirmez; ayrıntı adım adım kutusunda). */
export function yolculukDuyurusu(y: Yolculuk): { seviye: DuyuruSeviyesi | null; sayi: number } {
  let iptal = false;
  let sayi = 0;
  for (const e of y.legs) {
    const g = grupla(e.alerts);
    if (g.eslesen.length) iptal = true;
    sayi += g.eslesen.length + g.hat.length;
  }
  return { seviye: iptal ? "iptal" : sayi > 0 ? "duyuru" : null, sayi };
}
