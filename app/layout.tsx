import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Bitgraph: stand-up specials, bit by bit", template: "%s · Bitgraph" },
  description: "See the best and worst bits of every stand-up special, rated by fans.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="border-b border-stone-200 bg-white">
          <nav className="mx-auto flex max-w-3xl items-center justify-between gap-4 px-4 py-3">
            <Link href="/" className="font-semibold tracking-tight">Bitgraph</Link>
            <form action="/search" className="flex-1 max-w-sm">
              <input
                name="q"
                placeholder="Describe a bit: “the one about crocodiles”"
                className="w-full rounded-md border border-stone-300 px-3 py-1.5 text-sm"
              />
            </form>
          </nav>
        </header>
        <main className="mx-auto max-w-3xl px-4 py-8">{children}</main>
      </body>
    </html>
  );
}
