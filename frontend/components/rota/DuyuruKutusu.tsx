"use client";
import { grupla, type DuyuruSeviyesi } from "@/lib/duyuru";
import { useDil } from "@/lib/i18n";
import type { Duyuru } from "@/lib/plan";
import { Uyari } from "@/components/rota/Ikonlar";

/** Seçenek kartındaki küçük rozet (kart tek bir düğme olduğundan etkileşimsiz): "Sefer iptal" (kırmızı) ya da "N duyuru" (amber). */
export function DuyuruRozeti({ seviye, sayi }: { seviye: DuyuruSeviyesi; sayi: number }) {
  const { t } = useDil();
  const iptal = seviye === "iptal";
  return (
    <p className={`mt-2 inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[12px] font-semibold ${iptal ? "bg-hata-zemin text-hata" : "bg-iskele-zemin text-murekkep"}`}>
      <Uyari className="text-sm" />
      {iptal ? t.duyuru.rozetIptal : t.duyuru.rozetDuyuru(sayi)}
    </p>
  );
}

/** Adım adım listede bir otobüs etabının duyuruları: açılır bölüm (<details>), eşleşen sefer iptali varsa varsayılan açık. */
export default function DuyuruKutusu({ duyurular }: { duyurular: Duyuru[] }) {
  const { t } = useDil();
  const g = grupla(duyurular);
  const toplam = g.eslesen.length + g.hat.length + g.digerSefer.length;
  if (toplam === 0) return null;
  const iptal = g.eslesen.length > 0;
  return (
    <details open={iptal} className={`mt-2.5 rounded-xl px-3 py-2 text-[13px] ${iptal ? "bg-hata-zemin text-hata" : "bg-iskele-zemin text-murekkep"}`}>
      <summary className="flex cursor-pointer items-center gap-1.5 font-semibold">
        <Uyari className="shrink-0 text-base" />
        {iptal ? t.duyuru.seferIptal : t.duyuru.baslik}
      </summary>
      <ul className="m-0 mt-2 list-none space-y-2 p-0">
        {g.eslesen.map((d, i) => (
          <li key={`e${i}`}>
            <p className="font-semibold">{d.time && d.stop ? t.duyuru.seferIptalDetay(d.time, d.stop) : d.message}</p>
            <p className="mt-0.5 break-words text-[12px] opacity-90">{d.message}</p>
          </li>
        ))}
        {g.hat.map((d, i) => (
          <li key={`h${i}`}>
            <p className="text-[12px] font-semibold opacity-80">{t.duyuru.hatDuyurusu}{d.recorded_at ? ` · ${t.duyuru.kayit(d.recorded_at)}` : ""}</p>
            <p className="mt-0.5 break-words">{d.message}</p>
          </li>
        ))}
        {g.digerSefer.length > 0 && (
          <li className="text-[12px] opacity-90">
            <p>{t.duyuru.digerSeferler(g.digerSefer.length)}</p>
            <ul className="m-0 mt-1 list-none space-y-0.5 p-0">
              {g.digerSefer.map((d, i) => (
                <li key={`d${i}`} className="break-words">{d.time && d.stop ? t.duyuru.digerSeferSatir(d.time, d.stop) : d.message}</li>
              ))}
            </ul>
          </li>
        )}
      </ul>
      <p className="mt-2 text-[11px] opacity-70">{t.duyuru.kaynak}</p>
    </details>
  );
}
