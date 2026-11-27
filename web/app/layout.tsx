import type { Metadata, Viewport } from "next";
import { Commissioner } from "next/font/google";

import { I18nProvider } from "@/lib/i18n";

import "./globals.css";

const commissioner = Commissioner({
  variable: "--font-sans",
  subsets: ["latin", "greek"],
  // FLAR (flared terminals) for headlines; VOLM (volume) only for the landing's display type.
  axes: ["FLAR", "VOLM"],
});

export const metadata: Metadata = {
  title: "Pyxis: the compass for your money",
  description:
    "An AI finance team for your business and your household, on Bank of Cyprus open banking. Like a ship's compass, it shows the way; you decide.",
};

export const viewport: Viewport = { themeColor: "#0b2a30" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${commissioner.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">
        <I18nProvider>{children}</I18nProvider>
      </body>
    </html>
  );
}
