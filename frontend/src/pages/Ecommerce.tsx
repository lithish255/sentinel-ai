import React, { useEffect, useState } from "react";
import { ExternalLink, Globe, MessageSquare, RefreshCw } from "lucide-react";
import { apiRequest, formatTime, humanize, resolveApiUrl } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export function Ecommerce() {
  const [sites, setSites] = useState<any[]>([]);
  const [cases, setCases] = useState<any[]>([]);
  const [newSite, setNewSite] = useState({ site_name: "", url: "", case_id: "" });
  const [msgText, setMsgText] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const load = async () => {
    try {
      const [s, c] = await Promise.all([apiRequest("/api/ecommerce"), apiRequest("/api/cases")]);
      setSites(s);
      setCases(c);
      if (!newSite.case_id && c.length) {
        setNewSite((prev) => ({ ...prev, case_id: c[0].id }));
      }
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const addSite = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiRequest("/api/ecommerce", {
        method: "POST",
        body: JSON.stringify({ ...newSite, is_authorized: true, is_demo: false }),
      });
      setNewSite({ ...newSite, site_name: "", url: "" });
      setInfo("Authorized website scanned and snapshot preserved with SHA-256 hash.");
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const rescan = async (id: string) => {
    setError("");
    try {
      await apiRequest(`/api/ecommerce/${id}/scan`, { method: "POST" });
      setInfo("Website DOM re-analyzed and snapshot hash refreshed.");
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const interact = async (siteId: string, ifaceIdx: number) => {
    const text = (msgText[siteId] || "Please confirm your registered business name, GST details, and order invoice terms.").trim();
    setError("");
    try {
      const res = await apiRequest(`/api/ecommerce/${siteId}/interact`, {
        method: "POST",
        body: JSON.stringify({ interface_index: ifaceIdx, message_text: text }),
      });
      if (!res.ok) {
        setError(res.error || "Interaction failed");
      } else {
        setInfo("Permitted communication interaction logged and preserved in Digital Evidence Centre.");
        setMsgText({ ...msgText, [siteId]: "" });
        await load();
      }
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div>
      {error && <div className="notice notice-danger">{error}</div>}
      {info && <div className="notice notice-ok">{info}</div>}

      <div className="notice notice-info">
        <Globe size={16} />
        <div>
          <strong>Adaptive E-Commerce Inspection:</strong> Demonstrates layout-agnostic analysis across two differently structured
          authorized test storefronts: <strong>NovaDeals</strong> (modern card-grid + JSON REST chat widget) and{" "}
          <strong>ApexKart</strong> (classic HTML table catalog + POST enquiry form). Refuses to bypass login walls or CAPTCHAs.
        </div>
      </div>

      {/* Add authorized URL */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Register &amp; Analyze Authorized E-Commerce Test URL</h3>
        </div>
        <form onSubmit={addSite} className="card-body">
          <div className="grid-3">
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Storefront Name</label>
              <input className="input" required value={newSite.site_name} onChange={(e) => setNewSite({ ...newSite, site_name: e.target.value })} placeholder="Authorized Test Store" />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Approved URL</label>
              <input className="input" required value={newSite.url} onChange={(e) => setNewSite({ ...newSite, url: e.target.value })} placeholder="http://127.0.0.1:8000/test-sites/novadeals" />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Link to Case</label>
              <select className="select" value={newSite.case_id} onChange={(e) => setNewSite({ ...newSite, case_id: e.target.value })}>
                {cases.map((c) => <option key={c.id} value={c.id}>{c.case_ref}</option>)}
              </select>
            </div>
          </div>
          <div style={{ marginTop: 10, display: "flex", justifyContent: "flex-end" }}>
            <button type="submit" className="btn btn-primary btn-sm">Scan Approved Website</button>
          </div>
        </form>
      </div>

      {/* Site Cards */}
      <div className="grid-2">
        {sites.map((s) => (
          <div key={s.id} className="card" style={{ borderTop: "3px solid #0A1D37" }}>
            <div className="card-header">
              <div>
                <h3 className="card-title">{s.site_name}</h3>
                <div className="mono" style={{ fontSize: 10.8, color: "#64748b", marginTop: 2 }}>{s.url}</div>
              </div>
              <div style={{ display: "flex", gap: 6 }}>
                <a className="btn btn-sm" href={resolveApiUrl(s.url)} target="_blank" rel="noreferrer">
                  <ExternalLink size={12} /> Open
                </a>
                <button className="btn btn-sm" onClick={() => rescan(s.id)}><RefreshCw size={12} /></button>
              </div>
            </div>
            <div className="card-body">
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }}>
                <StatusBadge value={s.status} />
                <span className="badge badge-info">Layout: {humanize(s.layout_type)}</span>
                {s.is_demo && <span className="badge badge-warn">Authorized Test Site</span>}
              </div>

              <div style={{ fontSize: 12, color: "#334155", marginBottom: 10 }}>{s.analysis_notes}</div>

              {s.snapshot_hash && (
                <div className="mono" style={{ fontSize: 10.4, color: "#64748b", marginBottom: 10 }}>
                  Snapshot SHA-256: {s.snapshot_hash.slice(0, 32)}… | {formatTime(s.last_scanned_at)}
                </div>
              )}

              <div style={{ marginBottom: 10 }}>
                <strong style={{ fontSize: 12 }}>Detected Products ({s.products.length}):</strong>
                <ul style={{ margin: "4px 0 0", paddingLeft: 18, fontSize: 11.8 }}>
                  {s.products.map((p: any, idx: number) => (
                    <li key={idx}>
                      <strong>{p.name}</strong> — {p.price} <span className="mono" style={{ color: "#64748b" }}>({p.sku})</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div style={{ marginBottom: 10 }}>
                <strong style={{ fontSize: 12 }}>Seller Details:</strong>
                <div style={{ fontSize: 11.8, color: "#334155", background: "#f8fafc", border: "1px solid #d7dfe9", borderRadius: 5, padding: 8, marginTop: 4 }}>
                  {Object.entries(s.seller_info || {})
                    .filter(([k]) => k !== "raw_text")
                    .map(([k, v]) => (
                      <div key={k}><strong>{humanize(k)}:</strong> {String(v)}</div>
                    ))}
                </div>
              </div>

              <div style={{ marginBottom: 10 }}>
                <strong style={{ fontSize: 12 }}>Detected Communication Interfaces ({s.communication_interfaces.length}):</strong>
                <div style={{ marginTop: 5, display: "flex", flexDirection: "column", gap: 6 }}>
                  {s.communication_interfaces.map((iface: any, idx: number) => (
                    <div key={idx} style={{ border: "1px solid #d7dfe9", borderRadius: 5, padding: 8, fontSize: 11.5 }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <strong>{iface.label}</strong>
                        <span className="badge badge-neutral">{humanize(iface.type)}</span>
                      </div>
                      <div className="mono" style={{ fontSize: 10.5, color: "#64748b", marginTop: 2 }}>{iface.method} {iface.endpoint}</div>
                      {iface.method !== "LINK" && (
                        <div style={{ display: "flex", gap: 6, marginTop: 6 }}>
                          <input
                            className="input"
                            placeholder="Permitted enquiry message…"
                            value={msgText[s.id] ?? "Can you share your GST number and payment invoice terms?"}
                            onChange={(e) => setMsgText({ ...msgText, [s.id]: e.target.value })}
                          />
                          <button className="btn btn-primary btn-sm" onClick={() => interact(s.id, idx)}>
                            <MessageSquare size={12} /> Send
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {s.interactions.length > 0 && (
                <div>
                  <strong style={{ fontSize: 12 }}>Recorded Interactions ({s.interactions.length}):</strong>
                  <div style={{ maxHeight: 160, overflowY: "auto", marginTop: 5, background: "#f8fafc", border: "1px solid #d7dfe9", borderRadius: 5, padding: 8, fontSize: 11.3 }}>
                    {s.interactions.map((it: any, idx: number) => (
                      <div key={idx} style={{ borderBottom: "1px solid #e2e8f0", paddingBottom: 6, marginBottom: 6 }}>
                        <div><strong>Sent ({it.interface_type}):</strong> {it.sent_message}</div>
                        <div style={{ color: "#0f766e", marginTop: 2 }}>
                          <strong>Response (HTTP {it.http_status}):</strong>{" "}
                          {it.response?.reply || it.response?.acknowledgement || JSON.stringify(it.response).slice(0, 180)}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
