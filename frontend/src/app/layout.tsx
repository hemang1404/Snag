import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Geist, Geist_Mono, Instrument_Serif } from "next/font/google";
import { THEME_SCRIPT } from "@/components/theme-toggle";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });
const instrumentSerif = Instrument_Serif({
  variable: "--font-instrument-serif", subsets: ["latin"], weight: "400", style: ["normal", "italic"],
});

export const metadata: Metadata = {
  title: "Snag — catches what your tests let through",
  description:
    "Check a coding agent's change before you merge it. Snag reruns the tests in isolation, explores behaviour "
    + "they don't pin down, asks you up to three questions and turns your answers into tests.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    // The theme script adds the "dark" class before React hydrates, hence suppressHydrationWarning.
    <html lang="en" suppressHydrationWarning
      className={`${geistSans.variable} ${geistMono.variable} ${instrumentSerif.variable} h-full antialiased`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="flex min-h-full flex-col font-sans">{children}</body>
    </html>
  );
}
