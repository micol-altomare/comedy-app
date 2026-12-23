import Link from "next/link";
import { getComedian, getSpecials } from "@/lib/data";

export default function Home() {
  const specials = [...getSpecials()].sort((a, b) => (b.year ?? 0) - (a.year ?? 0) || a.title.localeCompare(b.title));
  return (
    <div className="space-y-6">
      <section>
        <h1 className="text-2xl font-semibold">Stand-up specials, bit by bit</h1>
        <p className="mt-1 text-stone-600">See where a special peaks and sags, skip to the best bits, and find the one you half-remember.</p>
      </section>
      <section>
        <h2 className="mb-2 text-sm font-medium uppercase tracking-wide text-stone-500">Specials</h2>
        <ul className="divide-y divide-stone-200 rounded-xl border border-stone-200 bg-white">
          {specials.map((s) => (
            <li key={s.slug}>
              <Link href={`/specials/${s.slug}`} className="flex items-center justify-between px-4 py-3 hover:bg-stone-50">
                <span>
                  <span className="font-medium">{s.title}</span>
                  <span className="text-stone-500"> · {getComedian(s.comedianId)?.name} · {s.platform} · {s.year}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
