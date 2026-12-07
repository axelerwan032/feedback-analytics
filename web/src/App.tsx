import { useQuery } from "@tanstack/react-query";
import { Activity, Layers, Moon, Search, Settings, Sun } from "lucide-react";
import { useEffect, useState } from "react";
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
type Theme = "light" | "dark";

/** Bulle de dialogue et quatre barres : la voix qui devient mesure. */
function Logo({ size = 36 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" className="shrink-0">
      <path
        d="M8 3h16a5 5 0 0 1 5 5v10a5 5 0 0 1-5 5h-9l-7 6v-6H8a5 5 0 0 1-5-5V8a5 5 0 0 1 5-5z"
        fill="var(--color-accent)"
      />
      <g fill="var(--t-surface)">
        <rect x="8.4" y="10" width="2.5" height="9" rx="1.25" />
        <rect x="12.9" y="7.5" width="2.5" height="14" rx="1.25" />
        <rect x="17.4" y="11" width="2.5" height="7" rx="1.25" opacity="0.7" />
        <rect x="21.9" y="13" width="2.5" height="3.5" rx="1.25" opacity="0.4" />
      </g>
    </svg>
  );
}

function useTheme() {
  const [theme, setTheme] = useState<Theme>(() =>
    document.documentElement.dataset.theme === "dark" ? "dark" : "light",
  );

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("fa_theme", theme);
    } catch {
      /* navigation privée : le choix ne sera pas mémorisé */
    }
  }, [theme]);

  return {
    theme,
    toggle: () => setTheme((value) => (value === "light" ? "dark" : "light")),
  };
}

export default function App() {
  const [tab, setTab] = useState<TabId>("overview");
  const [days, setDays] = useState(30);
  const { theme, toggle } = useTheme();

  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 10_000 });
  const workerAlive = health.data?.worker.alive ?? false;

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[248px_1fr]">
      <aside className="rail sticky top-0 flex h-screen flex-col justify-between border-r border-line bg-surface px-6 py-7">
        <div>
          <div className="flex items-center gap-3">
            <Logo />
            <div className="leading-none">
              <p className="font-display text-[22px] font-semibold tracking-tight">écho</p>
              <p className="mt-1 text-[9px] font-medium tracking-[0.18em] text-muted">
                FEEDBACK ANALYTICS
              </p>
            </div>
          </div>

          <p className="mt-4 text-[13px] text-muted">Chaque retour dit quelque chose.</p>

          <div className="rule my-6" />

          <nav className="flex flex-col gap-1" aria-label="Navigation principale">
            {TABS.map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  aria-current={active ? "page" : undefined}
                  className={`flex items-center gap-3 rounded-xl px-3 py-2 text-left text-[14px] transition-colors ${
                    active
                      ? "bg-accent-soft font-medium text-accent"
                      : "text-muted hover:bg-paper hover:text-ink"
                  }`}
                >
                  <Icon size={16} strokeWidth={1.7} />
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="space-y-3">
          <div className="rounded-xl border border-line px-3 py-3 text-[11px] text-muted">
            <div className="flex items-center gap-2">
              <span className={`h-1.5 w-1.5 rounded-full ${workerAlive ? "bg-pos" : "bg-warn"}`} />
              <span className="text-ink">{workerAlive ? "worker actif" : "worker à l'arrêt"}</span>
            </div>
            <p className="num mt-1">
              {health.data?.queue.pending ?? "·"} en file · {health.data?.queue.failed ?? "·"} en
              échec
            </p>
          </div>

          <div className="flex items-center justify-between">
            <span className="text-[11px] text-muted">
              {theme === "light" ? "thème clair" : "thème sombre"}
            </span>
            <button
              onClick={toggle}
              className="theme-toggle"
              aria-label={theme === "light" ? "Passer au thème sombre" : "Passer au thème clair"}
              title={theme === "light" ? "Thème sombre" : "Thème clair"}
            >
              {theme === "light" ? <Moon size={16} /> : <Sun size={16} />}
            </button>
          </div>
        </div>
      </aside>

      <main className="min-w-0 px-6 py-8 lg:px-12">
        <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-[10px] font-medium tracking-[0.2em] text-muted">
              {TABS.find((item) => item.id === tab)?.label.toUpperCase()}
            </p>
            <h2 className="mt-1.5 font-display text-[28px] font-semibold leading-tight">
              {tab === "overview" && "Ce que disent les clients"}
              {tab === "topics" && "Quarante thèmes, un seul entonnoir"}
              {tab === "explorer" && "Le verbatim, ligne par ligne"}
              {tab === "settings" && "Votre clé, votre modèle"}
            </h2>
          </div>

          {(tab === "overview" || tab === "topics") && (
            <div className="flex items-center gap-1 rounded-xl border border-line bg-surface p-1">
              {[7, 30, 90].map((value) => (
                <button
                  key={value}
                  onClick={() => setDays(value)}
                  className={`num rounded-lg px-3 py-1 text-xs transition-colors ${
                    days === value
                      ? "bg-accent text-on-accent"
                      : "text-muted hover:bg-paper hover:text-ink"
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
