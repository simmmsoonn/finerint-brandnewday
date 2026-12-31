import type { Metadata } from "next";
import { Arvo, Hanken_Grotesk, Source_Serif_4 } from "next/font/google";
import type { ReactNode } from "react";
import "@/styles/globals.css";
import { Providers } from "./providers";

const sans = Hanken_Grotesk({ subsets: ["latin"], variable: "--font-sans" });
const serif = Source_Serif_4({ subsets: ["latin"], variable: "--font-serif" });
const slab = Arvo({ subsets: ["latin"], weight: ["400", "700"], variable: "--font-slab", preload: false });

export const metadata: Metadata = { title: { default: "Fine Print", template: "%s · Fine Print" }, description: "Due diligence reports on Hong Kong companies, with a source for every fact." };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${serif.variable} ${slab.variable}`}>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
