import type { Metadata } from "next";
import { KitchenView } from "@/components/views/KitchenView";

export const metadata: Metadata = { title: "Kitchen" };

export default function Page() {
  return <KitchenView />;
}
