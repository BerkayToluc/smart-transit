"use client";
import { useRef } from "react";
import { DILLER } from "@/lib/i18n/dil";
import { useDil } from "@/lib/i18n";

/** Dil seçici (TR / EN). Radyo grubu: ok tuşlarıyla gezilir, seçili durum ekran okuyucuya bildirilir. */
export default function DilSecici() {
  const { dil, t, sec } = useDil();
  const kapsayici = useRef<HTMLDivElement>(null);

  const tusa = (e: React.KeyboardEvent, i: number) => {
    const yon = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
    if (!yon) return;
    e.preventDefault();
    const sonraki = (i + yon + DILLER.length) % DILLER.length;
    sec(DILLER[sonraki]);
    kapsayici.current?.querySelectorAll<HTMLButtonElement>('[role="radio"]')[sonraki]?.focus();
  };

  return (
    <div ref={kapsayici} role="radiogroup" aria-label={t.dil.etiket} className="inline-flex shrink-0 items-center gap-0.5 rounded-full bg-yuzey-2 p-0.5">
      {DILLER.map((d, i) => {
        const secili = dil === d;
        return (
          <button
            key={d}
            type="button"
            role="radio"
            aria-checked={secili}
            lang={d}
            aria-label={t.dil[d]}
            title={t.dil[d]}
            tabIndex={secili ? 0 : -1}
            onClick={() => sec(d)}
            onKeyDown={(e) => tusa(e, i)}
            className={`h-8 min-w-8 rounded-full px-2 text-[12px] font-bold uppercase tracking-wide transition-colors ${
              secili ? "bg-yuzey text-bogaz shadow-[var(--gol)]" : "text-murekkep-2 hover:text-murekkep"
            }`}
          >
            {d}
          </button>
        );
      })}
    </div>
  );
}
