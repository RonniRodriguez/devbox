import { useCallback, useEffect, useState } from "react";
import {
  checkHealth,
  createDevbox,
  destroyDevbox,
  ensureSshKeys,
  getDevbox,
  listDevboxes,
  sshKeysStatus,
  startDevbox,
  stopDevbox,
  type CreateDevboxInput,
  type Devbox,
} from "./api";
import CreateModal from "./components/CreateModal";
import DevboxCard from "./components/DevboxCard";

const ENGINEER_KEY = "devbox_engineer";
const TOKEN_KEY = "devbox_api_token";

export default function App() {
  const [engineer, setEngineer] = useState(
    () => localStorage.getItem(ENGINEER_KEY) || "engineer"
  );
  const [apiToken, setApiToken] = useState(() => localStorage.getItem(TOKEN_KEY) || "");
  const [devboxes, setDevboxes] = useState<Devbox[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [online, setOnline] = useState(false);
  const [version, setVersion] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [sshReady, setSshReady] = useState<boolean | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3000);
  };

  const load = useCallback(async () => {
    try {
      const health = await checkHealth();
      setOnline(true);
      setVersion(health.version);
      const [list, keys] = await Promise.all([listDevboxes(engineer), sshKeysStatus()]);
      setDevboxes(list);
      setSshReady(keys.exists);
      setError(null);
    } catch (e) {
      setOnline(false);
      setError(e instanceof Error ? e.message : "Cannot reach API");
    } finally {
      setLoading(false);
    }
  }, [engineer]);

  useEffect(() => {
    localStorage.setItem(ENGINEER_KEY, engineer);
  }, [engineer]);

  useEffect(() => {
    if (apiToken) localStorage.setItem(TOKEN_KEY, apiToken);
    else localStorage.removeItem(TOKEN_KEY);
  }, [apiToken]);

  useEffect(() => {
    load();
    const id = setInterval(load, 8000);
    return () => clearInterval(id);
  }, [load]);

  const hasActive = devboxes.some((d) =>
    ["creating", "pending", "destroying"].includes(d.status)
  );

  useEffect(() => {
    if (!hasActive) return;
    const id = setInterval(load, 4000);
    return () => clearInterval(id);
  }, [hasActive, load]);

  const wrap = async (id: string, fn: () => Promise<unknown>, msg: string) => {
    setBusy(id);
    try {
      await fn();
      showToast(msg);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action failed");
    } finally {
      setBusy(null);
    }
  };

  const handleCreate = async (input: CreateDevboxInput) => {
    try {
      await ensureSshKeys();
      setSshReady(true);
    } catch (e) {
      throw new Error(
        `SSH keys required. Run in terminal: devbox init\n\n${e instanceof Error ? e.message : e}`
      );
    }
    await createDevbox(input);
    showToast(`Creating ${input.devbox_id ?? "devbox"}…`);
    await load();
  };

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="logo">
          <div className="logo-icon">DB</div>
          <div>
            <h1>Devbox</h1>
            <p>Cloud dev environments</p>
          </div>
        </div>

        <div>
          <p className="nav-label">Your profile</p>
          <div className="field" style={{ marginTop: "0.5rem" }}>
            <label htmlFor="eng">Engineer</label>
            <input id="eng" value={engineer} onChange={(e) => setEngineer(e.target.value)} />
          </div>
        </div>

        <div>
          <p className="nav-label">API (optional)</p>
          <div className="field" style={{ marginTop: "0.5rem" }}>
            <label htmlFor="token">Bearer token</label>
            <input
              id="token"
              type="password"
              value={apiToken}
              onChange={(e) => setApiToken(e.target.value)}
              placeholder="DEVBOX_API_TOKEN"
            />
          </div>
        </div>

        <div className="connection">
          <span className={`dot ${online ? "" : "offline"}`} />
          {online ? `API v${version}` : "API offline"}
        </div>
        {online && sshReady === false && (
          <p className="sidebar-hint">SSH keys will be created automatically on first devbox.</p>
        )}
        {online && sshReady && (
          <p className="sidebar-hint ok">SSH keys: ~/.devbox/devbox</p>
        )}
      </aside>

      <main className="main">
        <header className="header">
          <div>
            <h2>My devboxes</h2>
            <p>Provision AWS development environments for {engineer}</p>
          </div>
          <button className="btn btn-primary" onClick={() => setShowCreate(true)} disabled={!online}>
            + Create devbox
          </button>
        </header>

        {error && (
          <div className="error-banner">
            <strong>API offline</strong>
            <p style={{ marginTop: "0.35rem" }}>{error}</p>
            <pre className="error-hint">devbox api serve</pre>
            <p className="error-sub">
              Then open{" "}
              <a href="http://localhost:8080" style={{ color: "var(--accent)" }}>
                http://localhost:8080
              </a>
            </p>
          </div>
        )}

        {loading ? (
          <p className="empty">Loading…</p>
        ) : devboxes.length === 0 ? (
          <div className="empty">
            <h3>No devboxes yet</h3>
            <p>Create your first cloud development environment.</p>
            <button
              className="btn btn-primary"
              style={{ marginTop: "1rem" }}
              onClick={() => setShowCreate(true)}
              disabled={!online}
            >
              Create devbox
            </button>
          </div>
        ) : (
          <div className="grid">
            {devboxes.map((d) => (
              <DevboxCard
                key={d.devbox_id}
                devbox={d}
                busy={busy}
                onStart={(id) => wrap(id, () => startDevbox(id), "Starting…")}
                onStop={(id) => wrap(id, () => stopDevbox(id), "Stopping…")}
                onDestroy={(id) => {
                  if (confirm(`Destroy devbox "${id}" and all AWS resources?`)) {
                    wrap(id, () => destroyDevbox(id), "Destroying…");
                  }
                }}
                onRefresh={async (id) => {
                  setBusy(id);
                  try {
                    await getDevbox(id);
                    await load();
                  } finally {
                    setBusy(null);
                  }
                }}
              />
            ))}
          </div>
        )}
      </main>

      {showCreate && (
        <CreateModal engineer={engineer} onClose={() => setShowCreate(false)} onCreate={handleCreate} />
      )}
      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
