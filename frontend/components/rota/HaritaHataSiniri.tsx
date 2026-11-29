"use client";
import { Component, type ReactNode } from "react";
import { useDil } from "@/lib/i18n";

function HataKutusu() {
  const { t } = useDil();
  return (
    <div role="alert" className="absolute inset-0 grid place-items-center bg-sis p-8 text-center">
      <div className="max-w-sm md:ml-[26rem]">
        <p className="text-[15px] font-semibold text-murekkep">{t.harita.hataBaslik}</p>
        <p className="mt-1 text-sm leading-relaxed text-murekkep-2">{t.harita.hataAciklama}</p>
      </div>
    </div>
  );
}

/** Harita bileşeni (Google betiği, anahtar, ağ) neden çökerse çöksün panel ayakta kalır. */
export default class HaritaHataSiniri extends Component<{ children: ReactNode }, { hata: boolean }> {
  state = { hata: false };

  static getDerivedStateFromError() {
    return { hata: true };
  }

  componentDidCatch(hata: unknown) {
    console.error("Harita çizilemedi:", hata);
  }

  render() {
    if (!this.state.hata) return this.props.children;
    return <HataKutusu />;
  }
}
