import { useQuery } from "@tanstack/react-query";
import { Activity, Layers, Search, Settings } from "lucide-react";
import { useState } from "react";
import { api } from "./api";
import Explorer from "./views/Explorer";
import Overview from "./views/Overview";
import SettingsView from "./views/SettingsView";
import Topics from "./views/Topics";

const TABS = [
  { id: "overview", label: "Vue d'ensemble", icon: Activity },
  { id: "topics", label: "Thèmes", icon: Layers },
  { id: "explorer", label: "Explorateur", icon: Search },
  { id: "settings", label: "Réglages", icon: Settings },
] as const;

type TabId = (typeof TABS)[number]["id"];

export default function App() {
  const [tab, setTab] = useState<TabId>("overview");
  const [days, setDays] = useState(30);

  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 10_000 });
  const workerAlive = health.data?.worker.alive ?? false;

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[232px_1fr]">
      <aside className="rail sticky top-0 flex h-screen flex-col justify-between border-r border-ink-line px-6 py-7">
        <div>
          <p className="num text-[10px] tracking-[0.28em] text-paper-dim">LOCAL · BYOK</p>
          <h1 className="mt-3 font-display text-2xl leading-[1.05]">
            Feedback
            <br />
            Analytics
          </h1>
          <div className="rule my-6" />
          <nav className="flex flex-col gap-1" aria-label="Navigation principale">
            {TABS.map((item, index) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  aria-current={active ? "page" : undefined}
                  className={`group flex items-center gap-3 py-2 text-left text-sm transition-colors ${
                    active ? "text-paper" : "text-paper-dim hover:text-paper"
                  }`}
                >
                  <span className="num text-[10px] tracking-widest text-paper-dim">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <Icon size={15} strokeWidth={1.5} />
                  <span className={active ? "font-medium" : ""}>{item.label}</span>
                  {active && <span className="ml-auto h-4 w-[2px] bg-flame" />}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="space-y-2 text-[11px] text-paper-dim">
          <div className="flex items-center gap-2">
            <span
              className={`h-1.5 w-1.5 rounded-full ${workerAlive ? "bg-teal" : "bg-amber"}`}
            />
            <span>{workerAlive ? "worker actif" : "worker à l'arrêt"}</span>
          </div>
          <p className="num">
            file : {health.data?.queue.pending ?? "·"} · échecs :{" "}
            {health.data?.queue.failed ?? "·"}
          </p>
          <p className="num opacity-60">v{health.data?.version ?? "0.1.0"}</p>
        </div>
      </aside>

      <main className="min-w-0 px-6 py-7 lg:px-12">
        <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="num text-[10px] tracking-[0.28em] text-paper-dim">
              {TABS.find((t) => t.id === tab)?.label.toUpperCase()}
            </p>
            <h2 className="mt-1 font-display text-3xl">
              {tab === "overview" && "Ce que disent les clients"}
              {tab === "topics" && "Quarante thèmes, un seul entonnoir"}
              {tab === "explorer" && "Le verbatim, ligne par ligne"}
              {tab === "settings" && "Vos clés, votre modèle"}
            </h2>
          </div>

          {(tab === "overview" || tab === "topics") && (
            <div className="flex items-center gap-1 border border-ink-line p-1">
              {[7, 30, 90].map((value) => (
                <button
                  key={value}
                  onClick={() => setDays(value)}
                  className={`num px-3 py-1 text-xs transition-colors ${
                    days === value
                      ? "bg-paper text-ink"
                      : "text-paper-dim hover:text-paper"
                  }`}
                >
                  {value} j
                </button>
              ))}
            </div>
          )}
        </header>

        {tab === "overview" && <Overview days={days} />}
        {tab === "topics" && <Topics days={days} />}
        {tab === "explorer" && <Explorer />}
        {tab === "settings" && <SettingsView />}
      </main>
    </div>
  );
}
