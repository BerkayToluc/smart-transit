"use client";
import Link from "next/link";
import { useDil } from "@/lib/i18n";

/** Gizlilik sayfası: metin lib/i18n/{tr,en}.ts içindeki `gizlilik` bölümünden gelir (iki dilde aynı bölüm sayısı, testle denetlenir). */
const ILETISIM_EPOSTA = "tolucberkay@gmail.com";
const ILETISIM_BOLUMU = 4;   // "Haklarınız ve iletişim" bölümü: son paragrafın altına e-posta bağlantısı konur

export default function GizlilikSayfasi() {
  const { t } = useDil();
  const g = t.gizlilik;
  return (
    <main className="min-h-dvh bg-sis px-5 py-8 text-murekkep">
      <article className="mx-auto max-w-[40rem]">
        <Link href="/" className="inline-flex min-h-11 items-center text-sm font-semibold text-bogaz underline-offset-4 hover:underline">
          {g.geri}
        </Link>
        <h1 className="font-display mt-2 text-[1.9rem] font-extrabold leading-tight">{g.baslik}</h1>
        <p className="mt-1 text-[13px] text-murekkep-2">{g.guncelleme}</p>
        <p className="mt-5 text-[16px] leading-relaxed">{g.ozet}</p>
        {g.bolumler.map((b, i) => (
          <section key={b.baslik} className="mt-7">
            <h2 className="font-display text-[1.2rem] font-bold">{b.baslik}</h2>
            {b.metin.map((m) => (
              <p key={m} className="mt-2 text-[16px] leading-relaxed text-murekkep">{m}</p>
            ))}
            {i === ILETISIM_BOLUMU && (
              <p className="mt-2 text-[16px]">
                <a href={`mailto:${ILETISIM_EPOSTA}`} className="inline-flex min-h-11 items-center font-semibold text-bogaz underline underline-offset-4">
                  {ILETISIM_EPOSTA}
                </a>
              </p>
            )}
          </section>
        ))}
      </article>
    </main>
  );
}
