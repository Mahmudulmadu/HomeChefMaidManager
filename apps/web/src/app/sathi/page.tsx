import type { Metadata } from "next";
import { Suspense } from "react";
import { SathiView } from "@/components/views/SathiView";

export const metadata: Metadata = { title: "Sathi" };

export default function Page() {
  return (
    <Suspense fallback={<p className="p-6 text-lg text-stone-600">Loading your Day Sheet…</p>}>
      <SathiView />
    </Suspense>
  );
}
