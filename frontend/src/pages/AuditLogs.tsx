import React, { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { apiRequest, formatTime, humanize } from "../api";

export function AuditLogs() {
  const [logs, setLogs] = useState<any[]>([]);
  const [actionFilter, setActionFilter] = useState("");
  const [chain, setChain] = useState<any>(null);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const qs = actionFilter ? `?action=${encodeURIComponent(actionFilter)}` : "";
      setLogs(await apiRequest(`/api/audit-logs${qs}`));
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const verifyChain = async () => {
    setError("");
    try {
      setChain(await apiRequest("/api/audit-logs/verify-chain"));
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div>
      {error && <div className="notice notice-danger">{error}</div>}

      <div className="toolbar" style={{ justifyContent: "space-between" }}>
        <div style={{ display: "flex", gap: 8 }}>
          <input
            className="input"
            style={{ width: 240 }}
            placeholder="Filter by action (e.g. login, evidence)…"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()}
          />
          <button className="btn" onClick={load}>Apply Filter</button>
        </div>
        <button className="btn btn-ok" onClick={verifyChain}>
          <ShieldCheck size={14} /> Verify Audit Hash Chain
        </button>
      </div>

      {chain && (
        <div className={`notice ${chain.intact ? "notice-ok" : "notice-danger"}`}>
          <strong>
            {chain.intact
              ? `Audit Hash Chain VERIFIED INTACT (${chain.checked} entries linked via SHA-256). Head hash: ${chain.head_hash?.slice(0, 24)}…`
              : `Audit Hash Chain BROKEN at entry ${chain.broken_at_id}!`}
          </strong>
        </div>
      )}

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Actor &amp; Role</th>
                <th>Action</th>
                <th>Entity</th>
                <th>Details</th>
                <th>Entry Hash</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="mono" style={{ whiteSpace: "nowrap", fontSize: 11 }}>{formatTime(l.created_at)}</td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{l.actor_name}</div>
                    <div style={{ fontSize: 10.5, color: "#64748b" }}>{humanize(l.actor_role)}</div>
                  </td>
                  <td><span className="badge badge-neutral">{l.action}</span></td>
                  <td className="mono" style={{ fontSize: 10.8 }}>{l.entity_type} {l.entity_id ? `:${l.entity_id.slice(0, 8)}` : ""}</td>
                  <td className="mono" style={{ fontSize: 10.4, maxWidth: 230, overflowWrap: "anywhere" }} title={JSON.stringify(l.details || {})}>
                    {Object.keys(l.details || {}).length
                      ? JSON.stringify(l.details).slice(0, 96) + (JSON.stringify(l.details).length > 96 ? "…" : "")
                      : "—"}
                  </td>
                  <td className="mono" style={{ fontSize: 10.5 }}>{l.entry_hash.slice(0, 14)}…</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
