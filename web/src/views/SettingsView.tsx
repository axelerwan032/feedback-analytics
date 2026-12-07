import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, getApiKey, setApiKey, type Provider } from "../api";

const KINDS = [
  { value: "gemini", label: "Google Gemini" },
  { value: "openai_compat", label: "OpenAI / Groq / Mistral / OpenRouter / DeepSeek" },
  { value: "ollama", label: "Ollama (local, sans clé)" },
  { value: "fake", label: "Démonstration (heuristique, sans réseau)" },
] as const;

function StatusDot({ status }: { status: string }) {
  const tone =
    status === "valid" ? "bg-teal" : status === "invalid" ? "bg-flame" : "bg-paper-dim";
  return <span className={`inline-block h-1.5 w-1.5 rounded-full ${tone}`} />;
}

export default function SettingsView() {
  const client = useQueryClient();
  const [key, setKey] = useState(getApiKey());
  const [saved, setSaved] = useState(false);

  const [form, setForm] = useState({
    kind: "gemini",
    label: "Gemini",
    model: "gemini-2.0-flash",
    base_url: "",
    api_key: "",
  });
  const [feedback, setFeedback] = useState<string | null>(null);

  const providers = useQuery({ queryKey: ["providers"], queryFn: api.providers });
  const health = useQuery({ queryKey: ["health"], queryFn: api.health });

  const create = useMutation({
    mutationFn: () =>
      api.createProvider({
        kind: form.kind,
        label: form.label,
        model: form.model,
        base_url: form.base_url || null,
        api_key: form.api_key || null,
        make_default: true,
      }),
    onSuccess: async () => {
      setFeedback("Fournisseur enregistré et activé.");
      setForm((current) => ({ ...current, api_key: "" }));
      await client.invalidateQueries({ queryKey: ["providers"] });
    },
    onError: (error: Error) => setFeedback(error.message),
  });

  const test = useMutation({
    mutationFn: (id: number) => api.testProvider(id),
    onSuccess: async (result) => {
      setFeedback(
        result.status === "valid"
          ? `Réponse valide en ${result.latency_ms} ms — thème ${result.sample?.topic_key ?? "·"}.`
          : `Échec : ${result.error ?? result.status}`,
      );
      await client.invalidateQueries({ queryKey: ["providers"] });
    },
    onError: (error: Error) => setFeedback(error.message),
  });

  const remove = useMutation({
    mutationFn: (id: number) => api.deleteProvider(id),
    onSuccess: () => client.invalidateQueries({ queryKey: ["providers"] }),
  });

  const activate = useMutation({
    mutationFn: (id: number) => api.setDefaultProvider(id),
    onSuccess: () => client.invalidateQueries({ queryKey: ["providers"] }),
  });

  const items: Provider[] = providers.data?.items ?? [];

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <section className="card rv p-6">
        <h3 className="font-display text-lg">Clé d'ingestion</h3>
        <p className="mt-2 text-sm text-paper-dim">
          Elle autorise l'envoi de retours et l'administration des fournisseurs. Elle vit dans
          votre navigateur, jamais côté serveur.
        </p>
        <div className="mt-4 flex gap-2">
          <input
            value={key}
            onChange={(event) => setKey(event.target.value)}
            aria-label="Clé API"
            className="num min-w-0 flex-1 border border-ink-line bg-ink px-3 py-2 text-sm"
          />
          <button
            onClick={() => {
              setApiKey(key);
              setSaved(true);
              window.setTimeout(() => setSaved(false), 1500);
              void client.invalidateQueries();
            }}
            className="bg-paper px-4 py-2 text-sm text-ink transition-opacity hover:opacity-85"
          >
            {saved ? "enregistrée" : "enregistrer"}
          </button>
        </div>

        <div className="rule my-5" />
        <dl className="space-y-1 text-sm text-paper-dim">
          <div className="flex justify-between">
            <dt>API</dt>
            <dd className="num">{health.data?.api ?? "·"}</dd>
          </div>
          <div className="flex justify-between">
            <dt>Worker</dt>
            <dd className="num">{health.data?.worker.alive ? "actif" : "arrêté"}</dd>
          </div>
          <div className="flex justify-between">
            <dt>File</dt>
            <dd className="num">
              {health.data?.queue.pending ?? "·"} en attente · {health.data?.queue.failed ?? "·"}{" "}
              en échec
            </dd>
          </div>
          <div className="flex justify-between">
            <dt>Taxonomie</dt>
            <dd className="num">{health.data?.catalog.topics ?? "·"} thèmes</dd>
          </div>
        </dl>
        {health.data && !health.data.worker.alive && (
          <p className="mt-4 border-l-2 border-amber pl-3 text-xs text-amber">
            Le worker est arrêté : les retours restent en file. Relancez
            <code className="num ml-1">python -m worker.run</code>.
          </p>
        )}
      </section>

      <section className="card rv p-6" style={{ animationDelay: "80ms" }}>
        <h3 className="font-display text-lg">Ajouter un fournisseur</h3>
        <div className="mt-4 space-y-3">
          <label className="block text-xs text-paper-dim">
            Type
            <select
              value={form.kind}
              onChange={(event) => setForm({ ...form, kind: event.target.value })}
              className="mt-1 w-full border border-ink-line bg-ink px-3 py-2 text-sm text-paper"
            >
              {KINDS.map((kind) => (
                <option key={kind.value} value={kind.value}>
                  {kind.label}
                </option>
              ))}
            </select>
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-xs text-paper-dim">
              Libellé
              <input
                value={form.label}
                onChange={(event) => setForm({ ...form, label: event.target.value })}
                className="mt-1 w-full border border-ink-line bg-ink px-3 py-2 text-sm text-paper"
              />
            </label>
            <label className="block text-xs text-paper-dim">
              Modèle
              <input
                value={form.model}
                onChange={(event) => setForm({ ...form, model: event.target.value })}
                className="num mt-1 w-full border border-ink-line bg-ink px-3 py-2 text-sm text-paper"
              />
            </label>
          </div>
          {form.kind === "openai_compat" && (
            <label className="block text-xs text-paper-dim">
              URL de base (vide = api.openai.com/v1)
              <input
                value={form.base_url}
                onChange={(event) => setForm({ ...form, base_url: event.target.value })}
                placeholder="https://api.groq.com/openai/v1"
                className="num mt-1 w-full border border-ink-line bg-ink px-3 py-2 text-sm text-paper"
              />
            </label>
          )}
          {form.kind !== "fake" && form.kind !== "ollama" && (
            <label className="block text-xs text-paper-dim">
              Clé API (chiffrée avant écriture, jamais réaffichée)
              <input
                type="password"
                value={form.api_key}
                onChange={(event) => setForm({ ...form, api_key: event.target.value })}
                className="num mt-1 w-full border border-ink-line bg-ink px-3 py-2 text-sm text-paper"
              />
            </label>
          )}
          <button
            onClick={() => create.mutate()}
            disabled={create.isPending}
            className="w-full bg-flame px-4 py-2 text-sm font-medium text-ink transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            {create.isPending ? "enregistrement…" : "enregistrer et activer"}
          </button>
          {feedback && <p className="text-xs text-paper-dim">{feedback}</p>}
        </div>
      </section>

      <section className="card rv p-6 lg:col-span-2" style={{ animationDelay: "140ms" }}>
        <h3 className="font-display text-lg">Fournisseurs configurés</h3>
        {items.length === 0 ? (
          <p className="mt-3 text-sm text-paper-dim">
            Aucun fournisseur : les retours sont analysés par l'heuristique locale. Ajoutez une
            clé pour obtenir des thèmes et des résumés de meilleure qualité.
          </p>
        ) : (
          <ul className="mt-4 divide-y divide-ink-line/70">
            {items.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center gap-3 py-3">
                <StatusDot status={item.status} />
                <div className="min-w-[180px] flex-1">
                  <p className="text-sm">
                    {item.label}{" "}
                    {item.is_default === 1 && (
                      <span className="num ml-2 text-[10px] uppercase tracking-widest text-teal">
                        actif
                      </span>
                    )}
                  </p>
                  <p className="num text-[11px] text-paper-dim">
                    {item.kind} · {item.model}
                    {item.masked_key ? ` · ${item.masked_key}` : ""}
                  </p>
                  {item.last_error && (
                    <p className="mt-1 text-[11px] text-flame">{item.last_error}</p>
                  )}
                </div>
                <button
                  onClick={() => test.mutate(item.id)}
                  className="border border-ink-line px-3 py-1 text-xs text-paper-dim transition-colors hover:text-paper"
                >
                  tester
                </button>
                {item.is_default !== 1 && (
                  <button
                    onClick={() => activate.mutate(item.id)}
                    className="border border-ink-line px-3 py-1 text-xs text-paper-dim transition-colors hover:text-paper"
                  >
                    activer
                  </button>
                )}
                <button
                  onClick={() => remove.mutate(item.id)}
                  className="border border-ink-line px-3 py-1 text-xs text-paper-dim transition-colors hover:text-flame"
                >
                  révoquer
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
