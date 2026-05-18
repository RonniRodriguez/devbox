import { useState } from "react";
import type { CreateDevboxInput } from "../api";

interface Props {
  engineer: string;
  onClose: () => void;
  onCreate: (input: CreateDevboxInput) => Promise<void>;
}

export default function CreateModal({ engineer, onClose, onCreate }: Props) {
  const [name, setName] = useState("");
  const [region, setRegion] = useState("us-west-2");
  const [instanceType, setInstanceType] = useState("t3.micro");
  const [goldenAmi, setGoldenAmi] = useState(false);
  const [autoStop, setAutoStop] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await onCreate({
        devbox_id: name.trim() || undefined,
        engineer,
        region,
        instance_type: instanceType,
        use_golden_ami: goldenAmi,
        enable_auto_stop: autoStop,
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create devbox");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <h3>Create devbox</h3>
        {error && <p className="card-error">{error}</p>}
        <form onSubmit={submit}>
          <div className="field">
            <label htmlFor="name">Name (optional)</label>
            <input id="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="my-devbox" />
          </div>
          <div className="field">
            <label htmlFor="engineer">Engineer</label>
            <input id="engineer" value={engineer} readOnly />
          </div>
          <div className="field">
            <label htmlFor="region">Region</label>
            <select id="region" value={region} onChange={(e) => setRegion(e.target.value)}>
              <option value="us-west-2">us-west-2</option>
              <option value="us-east-1">us-east-1</option>
              <option value="eu-west-1">eu-west-1</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="type">Instance type</label>
            <select id="type" value={instanceType} onChange={(e) => setInstanceType(e.target.value)}>
              <option value="t3.micro">t3.micro (free tier)</option>
              <option value="t3.small">t3.small</option>
              <option value="t3.medium">t3.medium</option>
              <option value="t3.large">t3.large (paid)</option>
            </select>
          </div>
          <label className="checkbox-row">
            <input type="checkbox" checked={goldenAmi} onChange={(e) => setGoldenAmi(e.target.checked)} />
            Use golden AMI (advanced — only if you ran <code>devbox ami build</code>)
          </label>
          <p className="modal-note">
            First time? Leave golden AMI <strong>off</strong>. SSH keys are created at ~/.devbox/ automatically.
          </p>
          <label className="checkbox-row">
            <input type="checkbox" checked={autoStop} onChange={(e) => setAutoStop(e.target.checked)} />
            Enable auto-stop (nightly + idle)
          </label>
          <div className="modal-actions">
            <button type="button" className="btn btn-ghost" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Creating…" : "Create devbox"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
