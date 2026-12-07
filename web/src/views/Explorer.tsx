import { useQuery } from "@tanstack/react-query";
import { useDeferredValue, useState } from "react";
import {
  api,
  formatDate,
  percent,
  sentimentColors,
  sentimentLabels,
  type FeedbackRow,
} from "../api";

function Score({ value }: { value: number | null }) {
  if (value === null) return <span className="text-paper-dim">·</span>;
  const tone = value > 0.15 ? "text-teal" : value < -0.15 ? "text-flame" : "text-paper-dim";
  return <span className={`num ${tone}`}>{value.toFixed(2)}</span>;
}

export default function Explorer() {
  const [query, setQuery] = useState("");
  const [sentiment, setSentiment] = useState("");
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<number | null>(null);
  const deferred = useDeferredValue(query);

  const list = useQuery({
    queryKey: ["feedback", deferred, sentiment, status],
    queryFn: () => api.feedback({ q: deferred, sentiment, status, limit: 50 }),
  });

  const detail = useQuery({
    queryKey: ["detail", selected],
    queryFn: () => api.detail(selected as number),
    enabled: selected !== null,
  });

  const rows: FeedbackRow[] = list.data?.items ?? [];

  return (
    <div className="grid gap-5 xl:grid-cols-[1.1fr_1fr]">
      <div className="space-y-4">
        <div className="space-y-2">
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Rechercher un retour (sans accents, insensible à la casse)"
            aria-label="Rechercher un retour"
            className="w-full border border-ink-line bg-ink-soft px-3 py-2 text-sm text-paper placeholder:text-paper-dim/70"
          />
          <div className="flex flex-wrap gap-2">
            <select
              value={sentiment}
              onChange={(event) => setSentiment(event.target.value)}
              aria-label="Filtrer par sentiment"
              className="flex-1 border border-ink-line bg-ink-soft px-3 py-2 text-sm text-paper"
            >
              <option value="">Tous sentiments</option>
              <option value="negative">Négatif</option>
              <option value="neutral">Neutre</option>
              <option value="mixed">Mitigé</option>
              <option value="positive">Positif</option>
            </select>
            <select
              value={status}
              onChange={(event) => setStatus(event.target.value)}
              aria-label="Filtrer par statut"
              className="flex-1 border border-ink-line bg-ink-soft px-3 py-2 text-sm text-paper"
            >
              <option value="">Tous statuts</option>
              <option value="analyzed">Analysé</option>
              <option value="queued">En file</option>
              <option value="failed">En échec</option>
            </select>
          </div>
        </div>

        <p className="num text-[11px] tracking-widest text-paper-dim">
          {list.data?.total ?? 0} RÉSULTAT{(list.data?.total ?? 0) > 1 ? "S" : ""}
        </p>

        <div className="card divide-y divide-ink-line/70">
          {list.isLoading && <p className="p-5 text-sm text-paper-dim">chargement…</p>}
          {list.error && <p className="p-5 text-sm text-flame">{list.error.message}</p>}
          {!list.isLoading && rows.length === 0 && (
            <p className="p-5 text-sm text-paper-dim">
              Aucun retour ne correspond. Essayez « retard », « remboursement » ou effacez les
              filtres.
            </p>
          )}
          {rows.map((row) => (
            <button
              key={row.id}
              onClick={() => setSelected(row.id)}
              className={`block w-full px-5 py-3 text-left transition-colors hover:bg-ink-line/30 ${
                selected === row.id ? "bg-ink-line/40" : ""
              }`}
            >
              <div className="flex items-center justify-between gap-3 text-[11px] text-paper-dim">
                <span className="num">
                  #{row.id} · {row.source} · {formatDate(row.created_at)}
                </span>
                <span className="flex items-center gap-2">
                  {row.sentiment && (
                    <span
                      className="inline-block h-2 w-2 rounded-full"
                      style={{ background: sentimentColors[row.sentiment] }}
                      title={sentimentLabels[row.sentiment]}
                    />
                  )}
                  <Score value={row.sentiment_score} />
                </span>
              </div>
              <p className="mt-1 line-clamp-2 text-sm text-paper">{row.content}</p>
              {row.topic_label && (
                <p className="num mt-1 text-[11px] text-paper-dim">
                  {row.topic_label} · conf. {percent(row.topic_confidence)}
                </p>
              )}
            </button>
          ))}
        </div>
      </div>

      <aside className="xl:sticky xl:top-7 xl:self-start">
        {selected === null ? (
          <div className="card p-6 text-sm text-paper-dim">
            Sélectionnez un retour à gauche : le texte original et son analyse s'afficheront
            côte à côte, avec l'historique des versions.
          </div>
        ) : detail.isLoading ? (
          <div className="card p-6 text-sm text-paper-dim">chargement du détail…</div>
        ) : detail.error ? (
          <div className="card p-6 text-sm text-flame">{detail.error.message}</div>
        ) : detail.data ? (
          <div className="card p-6">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="num text-[10px] tracking-[0.24em] text-paper-dim">
                  RETOUR #{detail.data.id}
                </p>
                <p className="num mt-1 text-xs text-paper-dim">
                  {detail.data.source} · {formatDate(detail.data.created_at)} ·{" "}
                  {detail.data.status}
                </p>
              </div>
              <button
                onClick={() => {
                  if (selected !== null) setSelected(selected);
                }}
                className="hidden"
                aria-hidden="true"
              />
            </div>

            <p className="mt-4 border-l-2 border-ink-line pl-4 text-sm leading-relaxed">
              {detail.data.content}
            </p>

            <dl className="mt-5 grid grid-cols-2 gap-3 text-sm">
              <div>
                <dt className="text-[11px] uppercase tracking-[0.12em] text-paper-dim">
                  Sentiment
                </dt>
                <dd className="mt-1">
                  {detail.data.sentiment ? sentimentLabels[detail.data.sentiment] : "·"}{" "}
                  <Score value={detail.data.sentiment_score} />
                </dd>
              </div>
              <div>
                <dt className="text-[11px] uppercase tracking-[0.12em] text-paper-dim">Thème</dt>
                <dd className="mt-1">{detail.data.topic_label ?? "·"}</dd>
              </div>
              <div>
                <dt className="text-[11px] uppercase tracking-[0.12em] text-paper-dim">
                  Urgence
                </dt>
                <dd className="mt-1">{detail.data.urgency ?? "·"}</dd>
              </div>
              <div>
                <dt className="text-[11px] uppercase tracking-[0.12em] text-paper-dim">
                  Produit par
                </dt>
                <dd className="num mt-1 text-xs">
                  {detail.data.predicted_by ?? "·"} · {detail.data.model ?? "·"}
                </dd>
              </div>
            </dl>

            {detail.data.summary && (
              <p className="mt-4 text-sm text-paper-dim">
                <span className="text-paper">Résumé :</span> {detail.data.summary}
              </p>
            )}

            {(detail.data.history?.length ?? 0) > 1 && (
              <div className="mt-5">
                <div className="rule mb-3" />
                <p className="text-[11px] uppercase tracking-[0.12em] text-paper-dim">
                  Historique des analyses
                </p>
                <ul className="mt-2 space-y-1 text-xs text-paper-dim">
                  {detail.data.history?.map((run) => (
                    <li key={run.run_no} className="num">
                      run {run.run_no} · {run.model} · {run.sentiment} ·{" "}
                      {run.is_current ? "courante" : "archivée"}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        ) : null}
      </aside>
    </div>
  );
}
