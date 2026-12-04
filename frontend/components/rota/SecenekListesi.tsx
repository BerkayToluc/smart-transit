"use client";
import { mesafeMetni, saatMetni, sureMetni, sureParcalari } from "@/lib/format";
import { useDil } from "@/lib/i18n";
import type { Dil } from "@/lib/i18n/dil";
import type { Mesajlar } from "@/lib/i18n/tr";
import { hatRengi, modKisa, yaziRengi } from "@/lib/modes";
import type { CanliBilgi, Etap, Yolculuk } from "@/lib/plan";
import AdimAdim, { type CanliKancasi } from "@/components/rota/AdimAdim";
import { DuyuruRozeti } from "@/components/rota/DuyuruKutusu";
import { Asagi, ModIkonu, Yurume } from "@/components/rota/Ikonlar";
import { grupla, yolculukDuyurusu } from "@/lib/duyuru";

/** İlk otobüs bacağının canlı durumu: canlı araç (yeşil nokta), tarifeye göre (canlı veri yok) ve "daha iyi alternatif" uyarısı. */
export function CanliSatiri({ l, guncelVaris }: { l: CanliBilgi; guncelVaris?: string }) {
  const { t } = useDil();
  const c = t.secenek.canli;
  if (l.source === "canli") {
    const sapma = l.delay_min ?? 0;
    return (
      <div className="mt-2 text-[13px] leading-snug">
        <p className="flex flex-wrap items-center gap-x-1.5 text-murekkep">
          <span className="h-2 w-2 shrink-0 rounded-full bg-[var(--mod-bus)] motion-safe:animate-pulse" aria-hidden="true" />
          <span className="font-semibold">{c.etiket}</span>
          <span>{c.yaklasir(l.route ?? "", l.stop ?? "", l.arrives_in_min ?? 0, l.wait_min ?? 0)}</span>
        </p>
        <p className={`mt-0.5 ${sapma >= 3 ? "text-hata" : "text-murekkep-2"}`}>
          {sapma >= 3 ? c.gec(sapma) : sapma <= -3 ? c.erken(-sapma) : c.uygun}
          {guncelVaris ? `. ${c.guncelVaris(saatMetni(guncelVaris))}` : ""}
        </p>
        {l.better_option !== undefined && (
          <p className="mt-1 rounded-lg bg-iskele-zemin px-2 py-1 font-semibold text-murekkep">
            {c.dahaIyi(l.better_option + 1, l.better_gain_min ?? 0)}
          </p>
        )}
      </div>
    );
  }
  return (
    <p className="mt-2 text-[12px] text-murekkep-3">
      {l.service_down
        ? c.servisYok
        : l.missed
          ? c.kacirildi(l.route ?? "", l.nearest_min ?? 0, l.reach_min ?? 0, saatMetni(l.planned_departure))
          : l.no_vehicle
            ? c.aracYok(l.route ?? "", saatMetni(l.planned_departure))
            : c.tarifeye}
    </p>
  );
}

/** Şeritte bölüm etiketi: kısa hat adı (M2, T1, 500T, Marmaray) olduğu gibi; uzun/anlaşılmaz kodlar
 * (ORT-BSK-EMN gibi vapur hatları) modun adıyla ("Vapur") gösterilir. Tam ad `title` ve ayrıntıda durur. */
export function seritEtiketi(e: Etap, t: Mesajlar): string {
  const ad = (e.route_short_name ?? "").trim();
  if (ad && ad.length <= 8 && !ad.includes("-")) return ad;
  return modKisa(t, e.mode) ?? ad;
}

// Bölümün en az genişliği (px): ikon + boşluklar + yazı. Yazı hiçbir zaman yarım kesilmesin diye genişlik buna göre.
const YAZI_PX = 7.6;
const bolumEnAz = (etiket: string) => Math.ceil(30 + etiket.length * YAZI_PX);
const YURUME_EN_AZ = 16;
const ARALIK = 3;

/** Zaman şeridi: her etap süresiyle orantılı; çubuğun toplam uzunluğu en uzun seçeneğe göredir.
 * Etiketler sığsın diye çubuk, içindeki yazıların en az genişliğinden daha dar olmaz. */
export function ZamanSeridi({ y, olcek }: { y: Yolculuk; olcek: number }) {
  const { t } = useDil();
  const etiketler = y.legs.map((e) => (e.type === "transit" ? seritEtiketi(e, t) : ""));
  const enAz =
    y.legs.reduce((t, e, i) => t + (e.type === "transit" ? bolumEnAz(etiketler[i]) : YURUME_EN_AZ), 0) + ARALIK * (y.legs.length - 1);
  return (
    <div
      className="flex h-7 items-stretch"
      style={{ width: `${Math.max(olcek, 0.28) * 100}%`, minWidth: `min(${enAz}px, 100%)`, gap: ARALIK }}
      aria-hidden="true"
    >
      {y.legs.map((e, i) => {
        const agirlik = Math.max(e.duration, 150);
        if (e.type === "walk") {
          return (
            <span
              key={i}
              className="serit-parca relative flex items-center justify-center text-murekkep-2"
              style={{ flex: `${agirlik} 1 0%`, minWidth: YURUME_EN_AZ }}
            >
              <span className="absolute inset-x-0 top-1/2 border-t-[3px] border-dotted border-murekkep-3" />
              {e.duration >= 420 && (
                <span className="relative z-10 grid h-6 w-6 place-items-center rounded-full bg-yuzey text-sm">
                  <Yurume />
                </span>
              )}
            </span>
          );
        }
        const renk = hatRengi(e.mode, e.route_short_name);
        const g = grupla(e.alerts);
        const iptal = g.eslesen.length > 0;
        const uyari = iptal || g.hat.length > 0;   // yalnız bu yolculuğu ilgilendiren duyuru; başka seferlerin iptali işaret koymaz
        return (
          <span
            key={i}
            title={`${e.route_short_name ?? ""} ${e.route_long_name ?? ""}`.trim()}
            className="serit-parca relative flex items-center justify-center gap-1 whitespace-nowrap rounded-md px-1.5 text-xs font-bold"
            style={{ flex: `${agirlik} 1 0%`, minWidth: bolumEnAz(etiketler[i]), background: renk, color: yaziRengi(renk) }}
          >
            <ModIkonu mod={e.mode} className="shrink-0 text-sm" />
            <span className="tnum">{etiketler[i]}</span>
            {uyari && (
              <span className={`absolute -right-1 -top-2 grid h-4 w-4 place-items-center rounded-full border text-[10px] font-extrabold leading-none ${iptal ? "border-hata bg-hata-zemin text-hata" : "border-murekkep-3 bg-iskele-zemin text-murekkep"}`}>!</span>
            )}
          </span>
        );
      })}
    </div>
  );
}

function ozet(y: Yolculuk, t: Mesajlar, dil: Dil): string {
  const araclar = y.legs.filter((e) => e.type === "transit").map((e) => e.route_short_name || e.mode);
  return t.secenek.ozet(sureMetni(y.total_duration, dil), saatMetni(y.departure_time), saatMetni(y.arrival_time), y.transfers, araclar.join(", "));
}

interface Props {
  secenekler: Yolculuk[];
  secili: number;       // haritada gösterilen seçenek
  detayAcik: boolean;   // seçili seçeneğin adım adım listesi açık mı
  onSec: (i: number) => void; // seçili karta tekrar basınca üst bileşen aç/kapa yapar
  canli?: CanliKancasi;
  /** Seçili seçeneğin yürüyüş etaplarının sokaklardan gerçek mesafe/süresi (etap indeksi -> bilgi) */
  gercekYurume?: Record<number, { metre: number; saniye: number }>;
}

export default function SecenekListesi({ secenekler, secili, detayAcik, onSec, canli, gercekYurume }: Props) {
  const { t, dil } = useDil();
  const enUzun = Math.max(...secenekler.map((s) => s.total_duration));
  const enHizli = secenekler.reduce((a, s, i) => (s.total_duration < secenekler[a].total_duration ? i : a), 0);
  const azAktarma = secenekler.reduce((a, s, i) => (s.transfers < secenekler[a].transfers ? i : a), 0);
  const enAzYuruyen = secenekler.reduce((a, s, i) => (s.walk_distance < secenekler[a].walk_distance ? i : a), 0);
  const etiket = (i: number): string | null => {
    if (secenekler.length < 2) return null;
    if (i === enHizli) return t.secenek.enHizli;
    if (i === azAktarma && secenekler[i].transfers < secenekler[enHizli].transfers) return t.secenek.enAzAktarma;
    if (i === enAzYuruyen && secenekler[i].walk_distance < secenekler[enHizli].walk_distance) return t.secenek.enAzYurume;
    return null;
  };

  return (
    <ul className="m-0 list-none divide-y divide-cizgi p-0" aria-label={t.secenek.liste}>
      {secenekler.map((y, i) => {
        const acik = i === secili && detayAcik;
        const eti = etiket(i);
        const duyuru = yolculukDuyurusu(y);
        return (
          <li key={i} className={acik ? "bg-yuzey" : ""}>
            <button
              type="button"
              aria-expanded={acik}
              aria-label={ozet(y, t, dil)}
              onClick={() => onSec(i)}
              className="relative block w-full px-5 py-4 text-left transition-colors hover:bg-yuzey-2"
            >
              {acik && <span className="absolute inset-y-3 left-0 w-1 rounded-r-full bg-iskele" />}
              <div className="flex items-start justify-between gap-3">
                <div className="font-display flex items-baseline gap-1 leading-none">
                  {sureParcalari(y.total_duration, dil).map((p) => (
                    <span key={p.birim} className="flex items-baseline gap-0.5">
                      <span className="tnum text-[2.1rem] font-bold">{p.n}</span>
                      <span className="mr-1 text-base font-semibold text-murekkep-2">{p.birim}</span>
                    </span>
                  ))}
                </div>
                <div className="flex flex-col items-end gap-1.5 pt-0.5">
                  <span className="tnum text-[15px] font-semibold text-murekkep">
                    {saatMetni(y.departure_time)}–{saatMetni(y.arrival_time)}
                  </span>
                  {eti && (
                    <span className="rounded-full bg-iskele-zemin px-2 py-0.5 text-xs font-semibold text-murekkep">{eti}</span>
                  )}
                </div>
              </div>
              <div className="mt-3">
                <ZamanSeridi y={y} olcek={y.total_duration / enUzun} />
              </div>
              {duyuru.seviye && <DuyuruRozeti seviye={duyuru.seviye} sayi={duyuru.sayi} />}
              {y.live && <CanliSatiri l={y.live} guncelVaris={y.adjusted_arrival_time} />}
              <div className="mt-2.5 flex items-center justify-between text-[13px] text-murekkep-2">
                <span className="flex gap-4">
                  <span>{y.transfers === 0 ? t.secenek.aktarmasiz : t.secenek.aktarma(y.transfers)}</span>
                  <span>{t.secenek.yurume(mesafeMetni(y.walk_distance, dil))}</span>
                </span>
                <Asagi className={`text-lg transition-transform ${acik ? "rotate-180" : ""}`} />
              </div>
            </button>
            {acik && (
              <div className="px-5 pb-5 pt-1">
                <AdimAdim yolculuk={y} canli={canli} gercekYurume={i === secili ? gercekYurume : undefined} />
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
