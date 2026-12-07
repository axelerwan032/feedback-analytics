import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { api, percent } from "../api";

export default function Topics({ days }: { days: number }) {
  const topics = useQuery({ queryKey: ["topics"], queryFn: api.topics });
  const [sort, setSort] = useState<"count" | "negative" | "score">("count");

  const items = useMemo(() => {
    const rows = [...(topics.data?.items ?? [])];
    if (sort === "count") rows.sort((a, b) => b.count - a.count);
    if (sort === "negative")
      rows.sort((a, b) => (b.negative_ratio ?? -1) - (a.negative_ratio ?? -1));
    if (sort === "score") rows.sort((a, b) => (a.avg_score ?? 9) - (b.avg_score ?? 9));
    return rows;
  }, [topics.data, sort]);

  const covered = items.reduce((sum, row) => sum + row.count, 0);
  const max = Math.max(1, ...items.map((row) => row.count));

  if (topics.isLoading) return <p className="num text-sm text-paper-dim">chargement…</p>;
  if (topics.error)
    return <p className="card border-flame/40 p-5 text-sm text-flame">{topics.error.message}</p>;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-paper-dim">
          <span className="num text-paper">{covered}</span> retours rattachés à un thème sur{" "}
          {days} jours, répartis sur <span className="num text-paper">{items.length - 1}</span>{" "}
          thèmes actifs.
        </p>
        <div className="flex items-center gap-1 border border-ink-line p-1">
          {(
            [
              ["count", "volume"],
              ["negative", "négativité"],
              ["score", "sentiment"],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              onClick={() => setSort(value)}
              className={`px-3 py-1 text-xs transition-colors ${
                sort === value ? "bg-paper text-ink" : "text-paper-dim hover:text-paper"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="card rv overflow-x-auto">
        <table className="w-full min-w-[640px] border-collapse text-sm">
          <thead>
            <tr className="border-b border-ink-line text-left text-[11px] uppercase tracking-[0.12em] text-paper-dim">
              <th className="px-5 py-3 font-normal">Thème</th>
              <th className="px-4 py-3 font-normal">Famille</th>
              <th className="px-4 py-3 text-right font-normal">Volume</th>
              <th className="px-4 py-3 text-right font-normal">Sentiment</th>
              <th className="px-4 py-3 text-right font-normal">Part nég.</th>
              <th className="w-[28%] px-5 py-3 font-normal">Poids</th>
            </tr>
          </thead>
          <tbody>
            {items.map((row) => (
              <tr
                key={row.key}
                className="border-b border-ink-line/60 transition-colors last:border-0 hover:bg-ink-line/30"
              >
                <td className="px-5 py-3">
                  <span className="block">{row.label}</span>
                  <span className="num text-[11px] text-paper-dim">{row.key}</span>
                </td>
                <td className="px-4 py-3 text-paper-dim">{row.family ?? "·"}</td>
                <td className="num px-4 py-3 text-right">{row.count}</td>
                <td className="num px-4 py-3 text-right text-paper-dim">
                  {row.avg_score === null ? "·" : row.avg_score.toFixed(2)}
                </td>
                <td className="num px-4 py-3 text-right">
                  <span
                    className={
                      (row.negative_ratio ?? 0) > 0.5 ? "text-flame" : "text-paper-dim"
                    }
                  >
                    {percent(row.negative_ratio)}
                  </span>
                </td>
                <td className="px-5 py-3">
                  <div className="h-1 w-full bg-ink-line">
                    <div
                      className="h-1 bg-paper-dim"
                      style={{ width: `${Math.round((row.count / max) * 100)}%` }}
                    />
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
