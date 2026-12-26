import React, { useEffect, useState } from "react";
import { RefreshCw, Send, ShieldCheck } from "lucide-react";
import { apiRequest, formatTime, humanize } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export function Integrations() {
  const [platforms, setPlatforms] = useState<any[]>([]);
  const [cases, setCases] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [result, setResult] = useState<any>(null);
  const [sending, setSending] = useState(false);

  const [dispatch, setDispatch] = useState({
    platform_key: "telegram",
    case_id: "",
    sender_handle: "@live_test_subject_tg",
    sender_display_name: "Authorized Test Participant (TG)",
    message_text:
      "Testing live Telegram webhook bridge! My offer portal is https://novadeals-demo.example and UPI is novaclearance@testupi. Call +91 98765 43210.",
    auto_reply: true,
    is_demo: true,
  });

  const load = async () => {
    try {
      const [p, c] = await Promise.all([apiRequest("/api/platforms"), apiRequest("/api/cases")]);
      setPlatforms(p);
      setCases(c);
      if (!dispatch.case_id && c.length) {
        setDispatch((prev) => ({ ...prev, case_id: c[0].id }));
      }
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const refreshHealth = async () => {
    setError("");
    try {
      setPlatforms(await apiRequest("/api/platforms/refresh", { method: "POST" }));
    } catch (err: any) {
      setError(err.message);
    }
  };

  const sendTestWebhook = async (e: React.FormEvent) => {
    e.preventDefault();
    setSending(true);
    setError("");
    setResult(null);
    try {
      const res = await apiRequest("/api/sandbox/send", {
        method: "POST",
        body: JSON.stringify(dispatch),
      });
      setResult(res);
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSending(false);
    }
  };

  return (
    <div>
      {error && <div className="notice notice-danger">{error}</div>}

      <div className="notice notice-info">
        <ShieldCheck size={16} />
        <div>
          <strong>Honest Integration Health Reporting:</strong> Only integrations configured with official API credentials or actively
          operating HMAC-signed Authorized Sandbox Webhook bridges are marked <strong>Connected</strong>. External platforms awaiting
          Meta/X app approvals honestly report <em>Pending Authorization</em>, <em>Restricted</em>, or <em>Unsupported</em>.
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Platform Connectors &amp; Integration Health Monitor (6 Platforms)</h3>
          <button className="btn btn-sm" onClick={refreshHealth}><RefreshCw size={13} /> Run Health Check</button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Platform</th>
                <th>Health Status</th>
                <th>Connector Type</th>
                <th>Traffic (In / Out)</th>
                <th>Webhook / Endpoint</th>
                <th>Permissions &amp; Limitations</th>
              </tr>
            </thead>
            <tbody>
              {platforms.map((p) => (
                <tr key={p.platform_key}>
                  <td>
                    <strong>{p.display_name}</strong>
                    <div className="mono" style={{ fontSize: 10.5, color: "#64748b" }}>{p.platform_key}</div>
                  </td>
                  <td>
                    <StatusBadge value={p.status} />
                    {p.is_live_api ? (
                      <div style={{ fontSize: 10.5, color: "#0f766e", marginTop: 2 }}>Live Official API</div>
                    ) : (
                      <div style={{ fontSize: 10.5, color: "#64748b", marginTop: 2 }}>Sandbox / Pending</div>
                    )}
                  </td>
                  <td>{humanize(p.connector_type)}</td>
                  <td className="mono">
                    {p.messages_received} / {p.messages_sent}
                    <div style={{ fontSize: 10, color: "#64748b" }}>{formatTime(p.last_message_at)}</div>
                  </td>
                  <td className="mono" style={{ fontSize: 10.4, maxWidth: 185, wordBreak: "break-all" }}>{p.webhook_url}</td>
                  <td style={{ fontSize: 11.4, maxWidth: 260 }}>
                    {p.permission_notes}
                    {p.last_error && <div style={{ color: "#b91c1c", marginTop: 3 }}>Note: {p.last_error}</div>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* End-to-End Authorized Sandbox Webhook Test Dispatcher */}
      <div className="card" style={{ borderTop: "3px solid #1B4D89" }}>
        <div className="card-header">
          <h3 className="card-title">Authorized End-to-End Webhook Test Dispatcher (Telegram &amp; WhatsApp)</h3>
        </div>
        <div className="card-body">
          <p style={{ marginTop: 0, fontSize: 12.2, color: "#475569" }}>
            Dispatches authentic Telegram Bot API or Meta WhatsApp Cloud API JSON webhook payloads through HMAC-SHA256 signature
            verification, immutable evidence hashing, entity extraction, fraud-pattern analysis, cross-platform correlation, and adaptive AI response generation.
          </p>
          <form onSubmit={sendTestWebhook}>
            <div className="grid-3">
              <div className="field">
                <label>Platform Schema</label>
                <select
                  className="select"
                  value={dispatch.platform_key}
                  onChange={(e) => {
                    const pk = e.target.value;
                    setDispatch({
                      ...dispatch,
                      platform_key: pk,
                      sender_handle: pk === "telegram" ? "@live_test_subject_tg" : "+919988776655",
                      sender_display_name: pk === "telegram" ? "Authorized Test Participant (TG)" : "Authorized Test Participant (WA)",
                    });
                  }}
                >
                  <option value="telegram">Telegram Bot API (Webhook Schema)</option>
                  <option value="whatsapp">WhatsApp Business Cloud API (Meta Schema)</option>
                </select>
              </div>
              <div className="field">
                <label>Target Case</label>
                <select className="select" value={dispatch.case_id} onChange={(e) => setDispatch({ ...dispatch, case_id: e.target.value })}>
                  {cases.map((c) => (
                    <option key={c.id} value={c.id}>{c.case_ref} — {c.title}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>Sender Handle (Authorized Test Account)</label>
                <input className="input" value={dispatch.sender_handle} onChange={(e) => setDispatch({ ...dispatch, sender_handle: e.target.value })} required />
              </div>
            </div>
            <div className="field">
              <label>Incoming Test Message Payload</label>
              <textarea className="textarea" rows={3} value={dispatch.message_text} onChange={(e) => setDispatch({ ...dispatch, message_text: e.target.value })} required />
            </div>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
              <label style={{ display: "flex", alignItems: "center", gap: 7, fontSize: 12 }}>
                <input type="checkbox" checked={dispatch.auto_reply} onChange={(e) => setDispatch({ ...dispatch, auto_reply: e.target.checked })} />
                Trigger adaptive AI response (honoring case mode &amp; guardrails)
              </label>
              <button type="submit" className="btn btn-primary" disabled={sending}>
                <Send size={13} /> {sending ? "Dispatching…" : "Dispatch Signed Webhook Message"}
              </button>
            </div>
          </form>

          {result && (
            <div className="notice notice-ok" style={{ marginTop: 14, flexDirection: "column" }}>
              <strong>End-to-End Webhook Pipeline Executed Successfully</strong>
              <div className="mono" style={{ fontSize: 11.2, marginTop: 4 }}>
                Schema: {result.schema} | HMAC Verified: YES ({result.results?.[0]?.hmac_sha256_prefix}…) | Extracted IDs:{" "}
                {result.results?.[0]?.extracted_count} | Fraud Leads: {result.results?.[0]?.fraud_findings_count} | Correlations:{" "}
                {result.results?.[0]?.relationships_count} | AI Status: {result.results?.[0]?.ai_outcome?.status}
              </div>
              {result.results?.[0]?.ai_outcome?.reply && (
                <div style={{ marginTop: 6, fontSize: 12 }}>
                  <strong>AI Adaptive Response:</strong> "{result.results[0].ai_outcome.reply}"
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
