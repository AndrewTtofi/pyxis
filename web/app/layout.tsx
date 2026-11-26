import type { Metadata, Viewport } from "next";
import { Commissioner } from "next/font/google";

import { I18nProvider } from "@/lib/i18n";

import "./globals.css";

const commissioner = Commissioner({
  variable: "--font-sans",
  subsets: ["latin", "greek"],
  axes: ["FLAR"],
});

export const metadata: Metadata = {
  title: "Tameio: your AI finance team",
  description: "See a cash shortfall 60 days early and close it with Bank of Cyprus.",
};

export const viewport: Viewport = { themeColor: "#0f2a44" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${commissioner.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">
        <I18nProvider>{children}</I18nProvider>
      </body>
    </html>
  );
}
