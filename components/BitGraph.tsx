"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { MIN_RATINGS, type Bit, type Score } from "@/lib/types";

type Point = { order: number; title: string; avg: number | null; count: number };

// scores: average rating per bit order. Empty until ratings are saved to Supabase (milestone 2).
export default function BitGraph({ bits, scores = {} }: { bits: Bit[]; scores?: Record<number, Score> }) {
  const data: Point[] = bits.map((b) => {
    const s = scores[b.order];
    const count = s?.count ?? 0;
    return { order: b.order, title: b.title, count, avg: s && count >= MIN_RATINGS ? s.avg : null };
  });
  const rated = data.filter((d) => d.avg !== null).length;

  return (
    <figure className="rounded-xl border border-stone-200 bg-white p-4">
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 10, right: 16, bottom: 10, left: 0 }}>
            <CartesianGrid stroke="#e7e5e4" vertical={false} />
            <XAxis dataKey="order" tickLine={false} label={{ value: "Bit", position: "insideBottom", offset: -4 }} />
            <YAxis domain={[1, 10]} ticks={[2, 4, 6, 8, 10]} tickLine={false} width={32} />
            <Tooltip
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const p = payload[0].payload as Point;
                return (
                  <div className="rounded-md border border-stone-200 bg-white px-3 py-2 text-sm shadow-sm">
                    <div className="font-medium">{p.order}. {p.title}</div>
                    <div className="text-stone-500">
                      {p.avg !== null ? `${p.avg.toFixed(1)} / 10 · ${p.count} ratings` : "Not enough ratings yet. Rate it."}
                    </div>
                  </div>
                );
              }}
            />
            <Line
              type="monotone"
              dataKey="avg"
              stroke="#c2410c"
              strokeWidth={2}
              connectNulls={false}
              isAnimationActive={false}
              dot={(props) => {
                const { cx, cy, payload, index } = props as { cx?: number; cy?: number; payload: Point; index: number };
                if (cx == null || cy == null || payload.avg === null) return <g key={index} />;
                return (
                  <circle
                    key={index}
                    cx={cx}
                    cy={cy}
                    r={5}
                    fill="#c2410c"
                    className="cursor-pointer"
                    onClick={() => document.getElementById(`bit-${payload.order}`)?.scrollIntoView({ behavior: "smooth" })}
                  />
                );
              }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-2 text-xs text-stone-500">
        {rated} of {bits.length} bits have at least {MIN_RATINGS} ratings. Click a point to jump to the bit.
      </figcaption>
      {/* Table version for screen readers (PRD watch-out). */}
      <table className="sr-only">
        <caption>Average rating per bit</caption>
        <tbody>
          {data.map((d) => (
            <tr key={d.order}><td>{d.order}. {d.title}</td><td>{d.avg ?? "not enough ratings"}</td></tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
