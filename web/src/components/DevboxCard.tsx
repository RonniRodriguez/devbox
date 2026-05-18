import type { Devbox } from "../api";

interface Props {
  devbox: Devbox;
  onStart: (id: string) => void;
  onStop: (id: string) => void;
  onDestroy: (id: string) => void;
  onRefresh: (id: string) => void;
  busy: string | null;
}

function statusClass(status: string): string {
  return `badge badge-${status}`;
}

export default function DevboxCard({ devbox, onStart, onStop, onDestroy, onRefresh, busy }: Props) {
  const isBusy = busy === devbox.devbox_id;
  const canStart = ["stopped", "stopping"].includes(devbox.status);
  const canStop = ["running", "pending"].includes(devbox.status);
  const isTerminal = ["destroying", "destroyed"].includes(devbox.status);
  const isCreating = ["creating", "pending"].includes(devbox.status);

  const copySsh = () => {
    if (devbox.ssh_hint) navigator.clipboard.writeText(devbox.ssh_hint);
  };

  return (
    <article className="card">
      <header className="card-header">
        <div>
          <div className="card-title">{devbox.devbox_id}</div>
          <p className="card-sub">{devbox.engineer}</p>
        </div>
        <span className={statusClass(devbox.status)}>{devbox.status}</span>
      </header>

      {devbox.error && <p className="card-error">{devbox.error}</p>}

      <dl className="meta">
        <dt>Instance</dt>
        <dd>{devbox.instance_id ?? "—"}</dd>
        <dt>Public IP</dt>
        <dd>{devbox.public_ip ?? "—"}</dd>
        <dt>Region</dt>
        <dd>{devbox.region}</dd>
        <dt>Type</dt>
        <dd>{devbox.instance_type}</dd>
      </dl>

      <div className="tags">
        {devbox.use_golden_ami && <span className="tag">golden ami</span>}
        {devbox.enable_auto_stop && <span className="tag">auto-stop</span>}
      </div>

      <div className="card-actions">
        {canStart && (
          <button className="btn btn-primary btn-sm" disabled={isBusy} onClick={() => onStart(devbox.devbox_id)}>
            Start
          </button>
        )}
        {canStop && (
          <button className="btn btn-ghost btn-sm" disabled={isBusy} onClick={() => onStop(devbox.devbox_id)}>
            Stop
          </button>
        )}
        {devbox.ssh_hint && devbox.status === "running" && (
          <button className="btn btn-ghost btn-sm" onClick={copySsh}>
            Copy SSH
          </button>
        )}
        {(isCreating || devbox.status === "running") && (
          <button className="btn btn-ghost btn-sm" disabled={isBusy} onClick={() => onRefresh(devbox.devbox_id)}>
            Refresh
          </button>
        )}
        {!isTerminal && (
          <button className="btn btn-danger btn-sm" disabled={isBusy} onClick={() => onDestroy(devbox.devbox_id)}>
            Destroy
          </button>
        )}
      </div>
    </article>
  );
}
