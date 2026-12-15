import type { ReactNode } from "react";
import { AppShell } from "@/components/AppShell";

export default function EmployerLayout({ children }: { children: ReactNode }) {
  return <AppShell>{children}</AppShell>;
}
