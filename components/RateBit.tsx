"use client";

import { useEffect, useState } from "react";

// v0 saves ratings in the browser so the flow can be tested with no backend.
// Milestone 2: POST to Supabase (one rating per user per bit, see supabase/schema.sql).
export default function RateBit({ id }: { id: string }) {
  const key = `rating:${id}`;
  const [value, setValue] = useState<number | null>(null);

  useEffect(() => {
    try {
      const saved = localStorage.getItem(key);
      if (saved) setValue(Number(saved));
    } catch {}
  }, [key]);

  function rate(n: number) {
    const next = value === n ? null : n; // tap again to remove
    setValue(next);
    try {
      if (next === null) localStorage.removeItem(key);
      else localStorage.setItem(key, String(next));
    } catch {}
  }

  return (
    <div className="flex flex-wrap items-center gap-1" aria-label="Rate this bit from 1 to 10">
      {Array.from({ length: 10 }, (_, i) => i + 1).map((n) => (
        <button
          key={n}
          onClick={() => rate(n)}
          aria-pressed={value === n}
          className={`h-7 w-7 rounded text-xs font-medium transition ${
            value !== null && n <= value ? "bg-orange-700 text-white" : "bg-stone-100 text-stone-600 hover:bg-stone-200"
          }`}
        >
          {n}
        </button>
      ))}
    </div>
  );
}
