import React, { useEffect, useState } from "react";
import { CheckCircle2, Clock, Plus, Search, X } from "lucide-react";
import { apiRequest, formatTime, humanize } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export function Cases({ onSelectCase }: { onSelectCase?: (id: string) => void }) {
  const [cases, setCases] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [timeline, setTimeline] = useState<any[]>([]);
  const [error, setError] = useState("");

  const [form, setForm] = useState({
    title: "",
    description: "",
    category: "fraudulent_ecommerce",
    priority: "high",
    engagement_objective: "Safely collect publicly disclosed website domains, seller contacts, and payment references.",
    engagement_limits: "No OTP/password requests. No financial transactions. Escalate threats or remote-access tools immediately.",
    is_demo: false,
  });

  const load = async () => {
    try {
      const qs = new URLSearchParams();
      if (search) qs.set("search", search);
      if (statusFilter) qs.set("status_filter", statusFilter);
      setCases(await apiRequest(`/api/cases?${qs.toString()}`));
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, [statusFilter]);

  const openDetail = async (id: string) => {
    try {
      const [d, tl] = await Promise.all([
        apiRequest(`/api/cases/${id}`),
        apiRequest(`/api/cases/${id}/timeline`),
      ]);
      setDetail(d);
      setTimeline(tl);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const createCase = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const created = await apiRequest("/api/cases", { method: "POST", body: JSON.stringify(form) });
      setShowModal(false);
      setForm({ ...form, title: "", description: "" });
      await load();
      await openDetail(created.id);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const authorizeCase = async (id: string) => {
    try {
      await apiRequest(`/api/cases/${id}/authorize`, { method: "POST" });
      await load();
      await openDetail(id);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const updateStatus = async (id: string, status: string) => {
    try {
      await apiRequest(`/api/cases/${id}`, { method: "PATCH", body: JSON.stringify({ status }) });
      await load();
      await openDetail(id);
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div>
      {error && <div className="notice notice-danger">{error}</div>}

      <div className="toolbar" style={{ justifyContent: "space-between" }}>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", flex: 1 }}>
          <div style={{ position: "relative", minWidth: 240 }}>
            <input
              className="input"
              placeholder="Search case ref, title, description…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && load()}
            />
          </div>
          <select className="select" style={{ width: 170 }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="pending_approval">Pending Approval</option>
            <option value="active">Active</option>
            <option value="paused">Paused</option>
            <option value="completed">Completed</option>
          </select>
          <button className="btn" onClick={load}><Search size={13} /> Search</button>
        </div>
        <button className="btn btn-primary" onClick={() => setShowModal(true)}>
          <Plus size={14} /> New Investigation Case
        </button>
      </div>

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Case Ref</th>
                <th>Title &amp; Category</th>
                <th>Mode</th>
                <th>Priority</th>
                <th>Status</th>
                <th>Linked Data</th>
                <th>Updated</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {cases.map((c) => (
                <tr key={c.id}>
                  <td className="mono"><strong>{c.case_ref}</strong></td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{c.title}</div>
                    <div style={{ fontSize: 11.2, color: "#64748b" }}>{humanize(c.category)}</div>
                  </td>
                  <td>{c.is_demo ? <span className="badge badge-warn">Demo</span> : <span className="badge badge-navy">Live</span>}</td>
                  <td><StatusBadge value={c.priority} /></td>
                  <td><StatusBadge value={c.status} /></td>
                  <td style={{ fontSize: 11.5 }}>
                    {c.conversation_count} conv • {c.identifier_count} IDs • {c.evidence_count} evd
                  </td>
                  <td className="mono" style={{ fontSize: 11.2 }}>{formatTime(c.updated_at)}</td>
                  <td>
                    <button className="btn btn-sm" onClick={() => openDetail(c.id)}>Inspect</button>
                  </td>
                </tr>
              ))}
              {!cases.length && (
                <tr><td colSpan={8} className="empty-state">No cases match the current filter.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Case Detail + Investigation Timeline */}
      {detail && (
        <div className="card" style={{ borderTop: "3px solid #1B4D89" }}>
          <div className="card-header">
            <div>
              <h3 className="card-title">{detail.case_ref} — {detail.title}</h3>
              <div style={{ fontSize: 11.5, color: "#64748b", marginTop: 2 }}>
                Authorized by: {detail.authorized_by || "Pending investigator approval"}
              </div>
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {detail.status === "pending_approval" && (
                <button className="btn btn-ok btn-sm" onClick={() => authorizeCase(detail.id)}>
                  <CheckCircle2 size={13} /> Authorize Case
                </button>
              )}
              {detail.status === "active" && (
                <>
                  <button className="btn btn-sm" onClick={() => updateStatus(detail.id, "paused")}>Pause Case</button>
                  <button className="btn btn-primary btn-sm" onClick={() => updateStatus(detail.id, "completed")}>Mark Completed</button>
                </>
              )}
              {onSelectCase && (
                <button className="btn btn-sm" onClick={() => onSelectCase(detail.id)}>Open in AI Monitor</button>
              )}
              <button className="btn btn-sm" onClick={() => setDetail(null)}><X size={13} /></button>
            </div>
          </div>
          <div className="card-body">
            <div className="grid-2">
              <div>
                <p style={{ marginTop: 0 }}><strong>Description:</strong> {detail.description || "—"}</p>
                <p><strong>Approved Objective:</strong> {detail.engagement_objective}</p>
                <div className="notice notice-warn">
                  <span><strong>Boundary Limits:</strong> {detail.engagement_limits}</span>
                </div>
                <div style={{ fontSize: 12, marginTop: 8 }}>
                  <strong>Assigned Accounts ({detail.accounts.length}):</strong>{" "}
                  {detail.accounts.map((a: any) => `${a.account_handle} (${a.platform_name})`).join(", ") || "None"}
                </div>
                <div style={{ fontSize: 12, marginTop: 6 }}>
                  <strong>Assigned Test Websites ({detail.sites.length}):</strong>{" "}
                  {detail.sites.map((s: any) => s.site_name).join(", ") || "None"}
                </div>
              </div>
              <div>
                <h4 style={{ margin: "0 0 8px", fontSize: 12.5, display: "flex", alignItems: "center", gap: 6 }}>
                  <Clock size={14} color="#1B4D89" /> Investigation Timeline ({timeline.length} events)
                </h4>
                <div style={{ maxHeight: 260, overflowY: "auto", border: "1px solid #d7dfe9", borderRadius: 6, background: "#f8fafc", padding: 10 }}>
                  {timeline.map((t, idx) => (
                    <div key={idx} style={{ borderBottom: "1px solid #e2e8f0", padding: "6px 0", fontSize: 11.8 }}>
                      <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                        <strong>{t.label}</strong>
                        <span className="mono" style={{ fontSize: 10.5, color: "#64748b" }}>{formatTime(t.timestamp)}</span>
                      </div>
                      <div style={{ color: "#334155" }}>{t.summary}</div>
                    </div>
                  ))}
                  {!timeline.length && <div className="empty-state">No timeline entries yet.</div>}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* New Case Modal */}
      {showModal && (
        <div className="modal-backdrop">
          <div className="modal-card">
            <div className="card-header">
              <h3 className="card-title">Create New Investigation Case</h3>
              <button className="btn btn-sm" onClick={() => setShowModal(false)}><X size={13} /></button>
            </div>
            <form onSubmit={createCase} className="card-body">
              <div className="field">
                <label>Case Title *</label>
                <input className="input" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g., UPI Clearance Fraud Investigation" />
              </div>
              <div className="grid-2">
                <div className="field">
                  <label>Category</label>
                  <select className="select" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                    <option value="investment_fraud">Investment Fraud</option>
                    <option value="fake_employment">Fake Employment</option>
                    <option value="task_fraud">Task-Based Fraud</option>
                    <option value="fraudulent_ecommerce">Fraudulent E-Commerce</option>
                    <option value="customer_care_impersonation">Customer-Care Impersonation</option>
                    <option value="loan_financial_fraud">Loan / Financial Fraud</option>
                  </select>
                </div>
                <div className="field">
                  <label>Priority</label>
                  <select className="select" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Critical</option>
                  </select>
                </div>
              </div>
              <div className="field">
                <label>Description</label>
                <textarea className="textarea" rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              </div>
              <div className="field">
                <label>Approved Engagement Objective</label>
                <textarea className="textarea" rows={2} value={form.engagement_objective} onChange={(e) => setForm({ ...form, engagement_objective: e.target.value })} />
              </div>
              <div className="field">
                <label>Ethical &amp; Safety Boundary Limits</label>
                <textarea className="textarea" rows={2} value={form.engagement_limits} onChange={(e) => setForm({ ...form, engagement_limits: e.target.value })} />
              </div>
              <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12, marginBottom: 14 }}>
                <input type="checkbox" checked={form.is_demo} onChange={(e) => setForm({ ...form, is_demo: e.target.checked })} />
                Mark as Controlled Demonstration / Test Case
              </label>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                <button type="button" className="btn" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Create Case (Pending Approval)</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
