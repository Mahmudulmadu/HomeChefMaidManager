import type { Metadata, Viewport } from "next";
import { PasscodePrompt } from "@/components/PasscodePrompt";
import { WakeNotice } from "@/components/WakeNotice";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "HomeChef", template: "%s · HomeChef" },
  description: "HomeChef: a household assistant for meals, staff and the morning brief. By Md. Mahmudul Hasan.",
  authors: [{ name: "Md. Mahmudul Hasan" }],
};

export const viewport: Viewport = {
  themeColor: "#1a7766",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full font-sans">
        {children}
        <WakeNotice />
        <PasscodePrompt />
      </body>
    </html>
  );
}
