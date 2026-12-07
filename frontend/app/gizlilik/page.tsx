import type { Metadata } from "next";
import GizlilikSayfasi from "@/components/rota/GizlilikSayfasi";

export const metadata: Metadata = {
  title: "Gizlilik: SmartTransit",
  description: "SmartTransit'in hangi verileri nerede sakladığı ve kimlerle paylaştığı.",
};

export default function Page() {
  return <GizlilikSayfasi />;
}
