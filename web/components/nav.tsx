"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [["/", "Play"], ["/map", "Map"], ["/data", "Data"]];
export function Nav() {
  const path = usePathname();
  return (
    <header className="top">
      <Link href="/" className="brand" aria-label="Rain Check, home">
        <svg viewBox="0 0 34 24" width="38" height="27" aria-hidden="true"><path fill="var(--ticket)" d="M2 0h19a3 3 0 0 0 6 0h5a2 2 0 0 1 2 2v20a2 2 0 0 1-2 2h-5a3 3 0 0 0-6 0H2a2 2 0 0 1-2-2V2a2 2 0 0 1 2-2z" /><path stroke="var(--ticket-ink)" strokeWidth="2" d="M5 5v5M9 5v14M13 5v5M17 5v8" /></svg>
        Rain Check
      </Link>
      <nav aria-label="Pages">{PAGES.map(([href, name]) => <Link key={href} href={href} aria-current={path === href ? "page" : undefined}>{name}</Link>)}</nav>
    </header>
  );
}
