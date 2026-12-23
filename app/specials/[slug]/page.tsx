import type { Metadata } from "next";
import { notFound } from "next/navigation";
import BitGraph from "@/components/BitGraph";
import RateBit from "@/components/RateBit";
import { bestWatchLink, formatTime, getComedian, getSpecial, getSpecials } from "@/lib/data";

type Props = { params: Promise<{ slug: string }> };

export function generateStaticParams() {
  return getSpecials().map((s) => ({ slug: s.slug }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const special = getSpecial((await params).slug);
  if (!special) return {};
  const who = getComedian(special.comedianId)?.name;
  return { title: `Best bits in ${special.title} by ${who}` };
}

export default async function SpecialPage({ params }: Props) {
  const special = getSpecial((await params).slug);
  if (!special) notFound();
  const comedian = getComedian(special.comedianId);

  return (
    <article className="space-y-6">
      <header>
        <p className="text-sm text-stone-500">
          {[comedian?.name, special.platform, special.year, special.runtimeMin && `${special.runtimeMin} min`].filter(Boolean).join(" · ")}
        </p>
        <h1 className="text-2xl font-semibold">
          {special.title}
          {special.status !== "published" && (
            <span className="ml-2 rounded bg-amber-100 px-2 py-0.5 align-middle text-xs font-medium uppercase text-amber-800">{special.status}</span>
          )}
        </h1>
        <p className="mt-1 text-stone-600">
          No ratings yet ·{" "}
          {special.watchUrl
            ? <a href={special.watchUrl} className="underline" target="_blank" rel="noreferrer">Where to watch</a>
            : <span>{special.platform || "Platform unknown"}</span>}
        </p>
      </header>

      <BitGraph bits={special.bits} />

      <section>
        <h2 className="mb-2 text-sm font-medium uppercase tracking-wide text-stone-500">Bits</h2>
        <ol className="space-y-3">
          {special.bits.map((bit) => {
            const time = formatTime(bit);
            const watch = bestWatchLink(special, bit);
            return (
            <li key={bit.order} id={`bit-${bit.order}`} className="scroll-mt-20 rounded-xl border border-stone-200 bg-white p-4">
              <div className="flex items-baseline justify-between gap-4">
                <h3 className="font-medium">{bit.order}. {bit.title}</h3>
                {time && <span className="shrink-0 text-xs text-stone-500">{time}</span>}
              </div>
              {bit.description
                ? <p className="mt-1 text-sm text-stone-600">{bit.description}</p>
                : <p className="mt-1 text-sm italic text-stone-400">No description yet.</p>}
              <div className="mt-2 flex flex-wrap gap-1">
                {bit.keywords.map((k) => <span key={k} className="rounded bg-stone-100 px-2 py-0.5 text-xs text-stone-600">{k}</span>)}
              </div>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                <RateBit id={`${special.slug}#${bit.order}`} />
                <a href={watch.url} target="_blank" rel="noreferrer" className="text-xs font-medium text-orange-800 underline">{watch.label}</a>
              </div>
            </li>
            );
          })}
        </ol>
      </section>
    </article>
  );
}
