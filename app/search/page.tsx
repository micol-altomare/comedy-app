import Link from "next/link";
import { formatTime } from "@/lib/data";
import { searchBits } from "@/lib/search";

type Props = { searchParams: Promise<{ q?: string }> };

export const metadata = { title: "Find a bit" };

export default async function SearchPage({ searchParams }: Props) {
  const q = ((await searchParams).q ?? "").trim();
  const results = q ? searchBits(q) : [];

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Find a bit</h1>
      <form className="flex gap-2">
        <input name="q" defaultValue={q} placeholder="Describe it in your own words" className="flex-1 rounded-md border border-stone-300 px-3 py-2" />
        <button className="rounded-md bg-stone-900 px-4 py-2 text-white">Search</button>
      </form>
      {q && !results.length && <p className="text-stone-600">No bits match “{q}” yet. We log misses to find gaps in the catalog.</p>}
      <ul className="space-y-3">
        {results.map((bit) => (
          <li key={`${bit.special.slug}-${bit.order}`} className="rounded-xl border border-stone-200 bg-white p-4">
            <Link href={`/specials/${bit.special.slug}#bit-${bit.order}`} className="font-medium hover:underline">{bit.title}</Link>
            <p className="text-sm text-stone-500">{[bit.comedian?.name, bit.special.title, formatTime(bit)].filter(Boolean).join(" · ")}</p>
            <p className="mt-1 text-sm text-stone-600">{bit.description}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
