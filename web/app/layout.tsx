import localFont from "next/font/local";
import { Nav } from "@/components/nav";
import "./globals.css";
const font = localFont({ src: "../fonts/mona-sans-latin-wdth-normal.woff2", weight: "200 900", declarations: [{ prop: "font-stretch", value: "75% 125%" }], variable: "--font", display: "swap" });
export const metadata = { title: "Rain Check", description: "Price rain cover for ten customers and try to beat the rain model" };
export const viewport = { themeColor: [{ media: "(prefers-color-scheme: light)", color: "#eef0ed" }, { media: "(prefers-color-scheme: dark)", color: "#101819" }] };
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={font.variable}>
      <body>
        <a className="skip" href="#main">Skip to content</a>
        <Nav />
        <main id="main">{children}</main>
      </body>
    </html>
  );
}
