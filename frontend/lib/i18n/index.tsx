"use client";
// Arayüz dili: Türkçe / English. Seçim localStorage'da saklanır (erişilemezse Türkçe); yönlendirme (alt yol) değişmez, böylece
// paylaşılan bağlantılar, PWA ve durak sayfaları aynı adreste kalır. Sunucu ve ilk istemci boyaması Türkçedir, seçim sonra uygulanır.
import { useCallback, useSyncExternalStore } from "react";
import { birimler, dilCoz, DIL_ANAHTARI, type Dil } from "./dil.ts";
import { en } from "./en.ts";
import { tr, type Mesajlar } from "./tr.ts";

const KATALOG: Record<Dil, Mesajlar> = { tr, en };
const dinleyiciler = new Set<() => void>();
const bildir = () => dinleyiciler.forEach((f) => f());

export function dilOku(): Dil {
  try {
    return dilCoz(window.localStorage.getItem(DIL_ANAHTARI));
  } catch {
    return "tr"; // gizli pencere / engelli depolama
  }
}

function htmlLang(dil: Dil) {
  document.documentElement.lang = dil;
}

export function dilKaydet(dil: Dil): void {
  try {
    window.localStorage.setItem(DIL_ANAHTARI, dil);
  } catch {
    /* depolama yoksa seçim yalnızca bu oturumda geçerli */
  }
  oturumDili = dil;
  htmlLang(dil);
  bildir();
}

// Depolama engelliyse seçimin en azından oturum boyunca korunması için bellekte de tutulur.
let oturumDili: Dil | null = null;
const anlikDil = (): Dil => (typeof window === "undefined" ? "tr" : (oturumDili ?? dilOku()));

function abone(cb: () => void): () => void {
  dinleyiciler.add(cb);
  const depo = (e: StorageEvent) => {
    if (e.key === DIL_ANAHTARI || e.key === null) {
      oturumDili = null;
      htmlLang(dilOku());
      cb();
    }
  };
  window.addEventListener("storage", depo);
  htmlLang(anlikDil()); // ilk bağlanışta <html lang> eşitlenir
  return () => {
    dinleyiciler.delete(cb);
    window.removeEventListener("storage", depo);
  };
}

/** React dışı kodun (örn. ağ hataları) o anki dilin metinlerine ulaşması için. */
export const mesajlar = (): Mesajlar => KATALOG[anlikDil()];

/** Anlık dil, metinler (`t`), birimler (`b`) ve seçici. */
export function useDil(): { dil: Dil; t: Mesajlar; b: ReturnType<typeof birimler>; sec: (d: Dil) => void } {
  const dil = useSyncExternalStore(abone, anlikDil, () => "tr" as Dil);
  const sec = useCallback((d: Dil) => dilKaydet(d), []);
  return { dil, t: KATALOG[dil], b: birimler(dil), sec };
}
