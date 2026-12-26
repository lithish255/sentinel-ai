import React, { useEffect, useState } from "react";
import { AlertTriangle, Check, Pause, Play, Send, Square, UserCheck } from "lucide-react";
import { apiRequest, formatTime, humanize } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export function ConversationMonitor({ filterCaseId }: { filterCaseId?: string }) {
  const [convs, setConvs] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [detail, setDetail] = useState<any>(null);
  const [manualText, setManualText] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const loadList = async () => {
    try {
      const qs = filterCaseId ? `?case_id=${filterCaseId}` : "";
      const list = await apiRequest(`/api/conversations${qs}`);
      setConvs(list);
      if (!selectedId && list.length) {
        setSelectedId(list[0].id);
      }
    } catch (err: any) {
      setError(err.message);
    }
  };

  const loadDetail = async (id: string) => {
    if (!id) return;
    try {
      setDetail(await apiRequest(`/api/conversations/${id}`));
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadList();
  }, [filterCaseId]);

  useEffect(() => {
    if (selectedId) loadDetail(selectedId);
  }, [selectedId]);

  const setMode = async (mode: string) => {
    if (!detail) return;
    setError("");
    setInfo("");
    try {
      await apiRequest(`/api/conversations/${detail.id}/control`, {
        method: "POST",
        body: JSON.stringify({ mode, reason: `Investigator selected ${mode}` }),
      });
      setInfo(`Conversation mode updated to ${humanize(mode)}.`);
      await loadList();
      await loadDetail(detail.id);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const sendManual = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail || !manualText.trim()) return;
    setError("");
    try {
      await apiRequest(`/api/conversations/${detail.id}/send-manual`, {
        method: "POST",
        body: JSON.stringify({ content: manualText }),
      });
      setManualText("");
      setInfo("Investigator message dispatched and preserved with SHA-256 hash.");
      await loadDetail(detail.id);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const approveDraft = async (actionId: string) => {
    if (!detail) return;
    setError("");
    try {
      await apiRequest(`/api/conversations/${detail.id}/approve-draft/${actionId}`, { method: "POST" });
      setInfo("AI draft reply approved, dispatched, and logged to immutable evidence.");
      await loadList();
      await loadDetail(detail.id);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const pendingDrafts = detail?.ai_actions?.filter(
    (a: any) => a.status === "pending_approval" && a.metadata?.suggested_reply
  ) || [];

  return (
    <div>
      {error && <div className="notice notice-danger">{error}</div>}
      {info && <div className="notice notice-ok">{info}</div>}

      <div className="grid-split">
        {/* Thread List */}
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-header">
            <h3 className="card-title">Monitored Threads ({convs.length})</h3>
          </div>
          <div style={{ maxHeight: 620, overflowY: "auto" }}>
            {convs.map((c) => (
              <button
                key={c.id}
                className={`conv-list-item ${selectedId === c.id ? "selected" : ""}`}
                onClick={() => setSelectedId(c.id)}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
                  <strong style={{ color: "#0A1D37" }}>{c.counterparty_handle}</strong>
                  <StatusBadge value={c.mode} />
                </div>
                <div style={{ fontSize: 11.2, color: "#64748b", marginTop: 3 }}>
                  {c.platform_name} • {c.message_count} msgs • AI {c.ai_turns_used}/{c.max_ai_turns}
                </div>
                {c.escalation_required && (
                  <div style={{ marginTop: 5 }}>
                    <span className="badge badge-danger"><AlertTriangle size={10} /> Escalation Required</span>
                  </div>
                )}
              </button>
            ))}
            {!convs.length && <div className="empty-state">No conversations recorded yet.</div>}
          </div>
        </div>

        {/* Active Thread Monitor & Investigator Controls */}
        <div className="card" style={{ marginBottom: 0 }}>
          {!detail ? (
            <div className="empty-state">Select a conversation to monitor and control.</div>
          ) : (
            <>
              <div className="card-header" style={{ flexWrap: "wrap" }}>
                <div>
                  <h3 className="card-title">
                    {detail.counterparty_handle} <StatusBadge value={detail.mode} />
                    {detail.is_demo && <span className="badge badge-warn">Demo</span>}
                  </h3>
                  <div style={{ fontSize: 11.5, color: "#64748b", marginTop: 2 }}>
                    {detail.platform_name} • AI turns: {detail.ai_turns_used}/{detail.max_ai_turns}
                  </div>
                </div>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  <button className="btn btn-sm btn-primary" onClick={() => setMode("ai_auto")} disabled={detail.mode === "terminated"}>
                    <Play size={12} /> AI Auto
                  </button>
                  <button className="btn btn-sm" onClick={() => setMode("ai_supervised")} disabled={detail.mode === "terminated"}>
                    Supervised
                  </button>
                  <button className="btn btn-sm btn-ok" onClick={() => setMode("manual_takeover")} disabled={detail.mode === "terminated"}>
                    <UserCheck size={12} /> Manual Takeover
                  </button>
                  <button className="btn btn-sm" onClick={() => setMode("paused")} disabled={detail.mode === "terminated"}>
                    <Pause size={12} /> Pause
                  </button>
                  <button className="btn btn-sm btn-danger" onClick={() => setMode("terminated")}>
                    <Square size={12} /> Terminate
                  </button>
                </div>
              </div>

              <div className="card-body">
                {detail.escalation_required && (
                  <div className="notice notice-danger">
                    <AlertTriangle size={16} />
                    <div>
                      <strong>Human Intervention Required:</strong> {detail.escalation_reason}
                    </div>
                  </div>
                )}

                {detail.ai_summary && (
                  <div className="notice notice-info" style={{ fontSize: 11.8 }}>
                    <span>{detail.ai_summary}</span>
                  </div>
                )}

                {/* Pending AI Draft Approvals */}
                {pendingDrafts.map((a: any) => (
                  <div key={a.id} className="notice notice-warn" style={{ justifyContent: "space-between", alignItems: "center" }}>
                    <div>
                      <strong>Pending AI Draft Reply ({a.model_used}):</strong>
                      <div style={{ marginTop: 3 }}>"{a.metadata.suggested_reply}"</div>
                      <div style={{ fontSize: 11, opacity: 0.85, marginTop: 2 }}>Reason: {a.reasoning}</div>
                    </div>
                    <button className="btn btn-ok btn-sm" onClick={() => approveDraft(a.id)}>
                      <Check size={13} /> Approve &amp; Send
                    </button>
                  </div>
                ))}

                {/* Original Immutable Messages */}
                <div className="msg-stream">
                  {detail.messages.map((m: any) => (
                    <div
                      key={m.id}
                      className={`msg-bubble ${m.direction === "inbound" ? "inbound" : m.sender_type === "investigator" ? "investigator" : "outbound"}`}
                    >
                      <div className="msg-meta">
                        <strong>{m.sender_handle} ({humanize(m.sender_type)})</strong>
                        <span className="mono">{formatTime(m.timestamp)}</span>
                      </div>
                      <div>{m.content}</div>
                      <div className="mono" style={{ fontSize: 9.8, color: "#64748b", marginTop: 5 }}>
                        SHA-256: {m.content_hash.slice(0, 22)}… • Immutable Original
                      </div>
                    </div>
                  ))}
                </div>

                {/* Manual Investigator Intervention Input */}
                <form onSubmit={sendManual} style={{ display: "flex", gap: 8, marginTop: 12 }}>
                  <input
                    className="input"
                    placeholder={detail.mode === "terminated" ? "Thread terminated" : "Send manual investigator reply (recorded in evidence)…"}
                    value={manualText}
                    onChange={(e) => setManualText(e.target.value)}
                    disabled={detail.mode === "terminated"}
                  />
                  <button type="submit" className="btn btn-navy" disabled={detail.mode === "terminated" || !manualText.trim()}>
                    <Send size={13} /> Send
                  </button>
                </form>

                {/* AI Decisions Log */}
                <div style={{ marginTop: 16 }}>
                  <h4 style={{ margin: "0 0 8px", fontSize: 12.5, color: "#0A1D37" }}>
                    AI Decisions &amp; Guardrail Audit ({detail.ai_actions.length})
                  </h4>
                  <div className="table-wrap" style={{ border: "1px solid #d7dfe9", borderRadius: 6 }}>
                    <table>
                      <thead>
                        <tr>
                          <th>Action</th>
                          <th>Reasoning</th>
                          <th>Boundary</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detail.ai_actions.map((a: any) => (
                          <tr key={a.id}>
                            <td style={{ whiteSpace: "nowrap" }}>
                              <strong>{humanize(a.action_type)}</strong>
                              <div className="mono" style={{ fontSize: 10 }}>{a.model_used}</div>
                            </td>
                            <td style={{ fontSize: 11.8 }}>{a.reasoning || a.decision_summary}</td>
                            <td><StatusBadge value={a.boundary_check} /></td>
                            <td><StatusBadge value={a.status} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
