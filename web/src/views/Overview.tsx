import { useQuery } from "@tanstack/react-query";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import {
  api,
  formatDate,
  percent,
  sentimentColors,
  sentimentLabels,
  type Sentiment,
  type TopicHit,
} from "../api";

const ORDER: Sentiment[] = ["positive", "neutral", "mixed", "negative"];

function Kpi({
  label,
  value,
  hint,
  delay,
}: {
  label: string;
  value: string;
  hint?: string;
  delay: number;
}) {
  return (
    <div className="card rv p-5" style={{ animationDelay: `${delay}ms` }}>
      <p className="text-[11px] uppercase tracking-[0.14em] text-paper-dim">{label}</p>
      <p className="num mt-3 text-4xl leading-none">{value}</p>
      {hint && <p className="mt-2 text-xs text-paper-dim">{hint}</p>}
    </div>
  );
}

export default function Overview({ days }: { days: number }) {
  const overview = useQuery({ queryKey: ["overview", days], queryFn: () => api.overview(days) });
  const series = useQuery({ queryKey: ["series", days], queryFn: () => api.timeseries(days) });

  const data = overview.data;
  const points = (series.data?.points ?? []).map((point) => ({
    ...point,
    label: formatDate(point.day),
    score: point.avg_score === null ? null : Math.round((point.avg_score + 1) * 50),
  }));

  if (overview.isLoading) {
    return <p className="num text-sm text-paper-dim">chargement des indicateurs…</p>;
  }
  if (overview.error) {
    return (
      <p className="card border-flame/40 p-5 text-sm text-flame">
        {overview.error.message}
      </p>
    );
  }
  if (!data) return null;

  const total = data.totals.feedback;
  const routing = data.routing;
  const routedTotal = routing.llm + routing.heuristic;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Kpi label="Retours reçus" value={String(total)} hint={`sur ${days} jours`} delay={0} />
        <Kpi
          label="Analysés"
          value={String(data.totals.analyzed)}
          hint={`${percent(total ? data.totals.analyzed / total : 0)} du volume`}
          delay={60}
        />
        <Kpi
          label="Satisfaction"
          value={data.satisfaction_score === null ? "·" : String(data.satisfaction_score)}
          hint="0 à 100, dérivé du sentiment"
          delay={120}
        />
        <Kpi
          label="En attente"
          value={String(data.totals.pending)}
          hint={`${data.totals.failed} en échec`}
          delay={180}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.35fr_1fr]">
        <section className="card rv p-6" style={{ animationDelay: "220ms" }}>
          <div className="flex items-baseline justify-between">
            <h3 className="font-display text-lg">Volume et sentiment</h3>
            <span className="num text-[10px] tracking-widest text-paper-dim">
              SCORE MOYEN / 100
            </span>
          </div>
          <div className="mt-5 h-64">
            {points.length === 0 ? (
              <p className="text-sm text-paper-dim">
                Aucun retour sur la période. Lancez le jeu de démonstration :
                <code className="num ml-2 text-flame">python -m scripts.seed</code>
              </p>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={points} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="score" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="var(--color-flame)" stopOpacity={0.45} />
                      <stop offset="100%" stopColor="var(--color-flame)" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="var(--color-ink-line)" vertical={false} />
                  <XAxis
                    dataKey="label"
                    tick={{ fill: "var(--color-paper-dim)", fontSize: 10 }}
                    stroke="var(--color-ink-line)"
                  />
                  <YAxis
                    domain={[0, 100]}
                    tick={{ fill: "var(--color-paper-dim)", fontSize: 10 }}
                    stroke="var(--color-ink-line)"
                  />
                  <Tooltip
                    contentStyle={{
                      background: "var(--color-ink-soft)",
                      border: "1px solid var(--color-ink-line)",
                      borderRadius: 2,
                      fontFamily: "var(--font-mono)",
                      fontSize: 12,
                    }}
                    labelStyle={{ color: "var(--color-paper-dim)" }}
                  />
                  <Area
                    type="monotone"
                    dataKey="score"
                    stroke="var(--color-flame)"
                    strokeWidth={1.6}
                    fill="url(#score)"
                    connectNulls
                  />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </section>

        <section className="card rv p-6" style={{ animationDelay: "280ms" }}>
          <h3 className="font-display text-lg">Répartition du sentiment</h3>
          <div className="mt-5 flex h-3 overflow-hidden rounded-sm">
            {ORDER.map((key) => (
              <div
                key={key}
                style={{
                  width: `${(data.sentiment[key] ?? 0) * 100}%`,
                  background: sentimentColors[key],
                }}
                title={`${sentimentLabels[key]} : ${percent(data.sentiment[key])}`}
              />
            ))}
          </div>
          <ul className="mt-5 space-y-2 text-sm">
            {ORDER.map((key) => (
              <li key={key} className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-paper-dim">
                  <span
                    className="inline-block h-2 w-2 rounded-full"
                    style={{ background: sentimentColors[key] }}
                  />
                  {sentimentLabels[key]}
                </span>
                <span className="num">{percent(data.sentiment[key])}</span>
              </li>
            ))}
          </ul>
          <div className="rule my-5" />
          <p className="text-xs leading-relaxed text-paper-dim">
            Part de retours non rattachés à un thème :{" "}
            <span className="num text-paper">{percent(data.other_ratio)}</span>.{" "}
            {routedTotal > 0 && (
              <>
                Analyse : <span className="num text-paper">{routing.heuristic}</span> en local,{" "}
                <span className="num text-paper">{routing.llm}</span> par modèle
                {routing.fallbacks > 0 && (
                  <>
                    , dont <span className="num text-amber">{routing.fallbacks}</span> replis après
                    échec fournisseur
                  </>
                )}
                .
              </>
            )}
          </p>
        </section>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {[
          {
            title: "Thèmes les plus négatifs",
            items: data.top_negative_topics,
            share: (item: TopicHit) => item.negative_ratio,
            suffix: "nég.",
          },
          {
            title: "Thèmes les plus positifs",
            items: data.top_positive_topics,
            // La liste est classée par volume de retours positifs : afficher la
            // part négative ici donnerait une contradiction à l'écran.
            share: (item: TopicHit) => 1 - item.negative_ratio,
            suffix: "pos.",
          },
        ].map((block, index) => (
          <section
            key={block.title}
            className="card rv p-6"
            style={{ animationDelay: `${340 + index * 60}ms` }}
          >
            <h3 className="font-display text-lg">{block.title}</h3>
            {block.items.length === 0 ? (
              <p className="mt-4 text-sm text-paper-dim">Rien à afficher sur la période.</p>
            ) : (
              <ul className="mt-5 space-y-3">
                {block.items.map((item) => (
                  <li key={item.key}>
                    <div className="flex items-baseline justify-between gap-3 text-sm">
                      <span>{item.label}</span>
                      <span className="num text-xs text-paper-dim">
                        {item.count} · {percent(block.share(item))} {block.suffix}
                      </span>
                    </div>
                    <div className="mt-1.5 h-1 w-full bg-ink-line">
                      <div
                        className="h-1"
                        style={{
                          width: `${Math.min(100, item.count * 3)}%`,
                          background:
                            index === 0 ? "var(--color-flame)" : "var(--color-teal)",
                        }}
                      />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        ))}
      </div>
    </div>
  );
}
