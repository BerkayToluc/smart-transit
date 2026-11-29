// Dil seçimi için saf (React'siz) yardımcılar: test edilebilir ve sunucuda da güvenle içe aktarılır.

export type Dil = "tr" | "en";
export const DILLER: readonly Dil[] = ["tr", "en"];
export const VARSAYILAN_DIL: Dil = "tr";
export const DIL_ANAHTARI = "smarttransit-dil";

/** Tarih/sayı biçimleri için yerel ayar. */
export const YEREL_AYAR: Record<Dil, string> = { tr: "tr-TR", en: "en-GB" };

/** Kullanıcı konumu "Konumum" / "My location" olarak adlandırılır; dil sonradan değişse de eski ad tanınır. */
export const KONUMUM_ADLARI: Record<Dil, string> = { tr: "Konumum", en: "My location" };
export const konumumMu = (metin: string): boolean => Object.values(KONUMUM_ADLARI).includes(metin.trim());

/** Saklanan seçim geçerliyse o dil; değilse Türkçe. (Tarayıcı diline göre kendiliğinden değişmez: seçim kullanıcıya aittir.) */
export function dilCoz(saklanan: string | null | undefined): Dil {
  return (DILLER as readonly string[]).includes(saklanan ?? "") ? (saklanan as Dil) : VARSAYILAN_DIL;
}

const BIRIMLER: Record<Dil, { dk: string; sa: string; km: string; m: string }> = {
  tr: { dk: "dk", sa: "sa", km: "km", m: "m" },
  en: { dk: "min", sa: "h", km: "km", m: "m" },
};
export const birimler = (dil: Dil) => BIRIMLER[dil];

/** Ondalık ayırıcı dile göre: 1,2 km (tr) / 1.2 km (en). */
export const ondalik = (n: number, hane: number, dil: Dil): string =>
  n.toFixed(hane).replace(".", dil === "tr" ? "," : ".");
