import React, { useEffect, useState } from "react";
import { Check, HelpCircle, RefreshCw, X } from "lucide-react";
import { apiRequest, humanize } from "../api";
import { AiExplanationPanel, ExplanationItem } from "../components/AiExplanationPanel";
import { CorrelationGraph } from "../components/CorrelationGraph";
import { StatusBadge } from "../components/StatusBadge";

export function Correlation() {
  const [rels, setRels] = useState<any[]>([]);
  const [graph, setGraph] = useState<{ nodes: any[]; edges: any[] }>({ nodes: [], edges: [] });
  const [matchType, setMatchType] = useState("");
  const [explain, setExplain] = useState<ExplanationItem | null>(null);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const load = async () => {
    try {
      const qs = matchType ? `?match_type=${matchType}` : "";
      const [r, g] = await Promise.all([
        apiRequest(`/api/correlations${qs}`),
        apiRequest("/api/correlations/graph"),
      ]);
      setRels(r);
      setGraph(g);
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, [matchType]);

  const rerun = async () => {
    setError("");
    setInfo("");
    try {
      const res = await apiRequest("/api/correlations/run", { method: "POST" });
      setInfo(`Correlation engine evaluated ${res.evaluated} relationship signal(s).`);
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const decide = async (id: string, status: "approved" | "rejected" | "needs_review") => {
    setError("");
    try {
      await apiRequest(`/api/correlations/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status, notes: `Investigator marked as ${status}` }),
      });
      setInfo(`Relationship updated to ${humanize(status)}.`);
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div>
      {error && <div className="notice notice-danger">{error}</div>}
      {info && <div className="notice notice-ok">{info}</div>}

      <div className="notice notice-warn">
        <span>
          <strong>Investigative Principle:</strong> Never conclude that two accounts belong to the same individual solely because
          they share one identifier. Exact matches, weaker handle similarities, and conflicting claims are displayed separately for human decision.
        </span>
      </div>

      {/* Interactive Relationship Graph */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Interactive Cross-Platform Relationship Graph</h3>
          <button className="btn btn-sm btn-primary" onClick={rerun}>
            <RefreshCw size={13} /> Re-Run Correlation Engine
          </button>
        </div>
        <div className="card-body">
          <CorrelationGraph nodes={graph.nodes} edges={graph.edges} />
        </div>
      </div>

      <div className="toolbar">
        <span style={{ fontSize: 12, fontWeight: 600, color: "#475569" }}>Filter Signal Type:</span>
        {[
          { k: "", l: "All Signals" },
          { k: "exact_match", l: "Exact Matches" },
          { k: "weak_similarity", l: "Weak Similarities" },
          { k: "conflict", l: "Conflicts" },
        ].map((opt) => (
          <button key={opt.k} className={`btn btn-sm ${matchType === opt.k ? "btn-navy" : ""}`} onClick={() => setMatchType(opt.k)}>
            {opt.l}
          </button>
        ))}
      </div>

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Match Type</th>
                <th>Linked Conversations / Accounts</th>
                <th>Identifier &amp; Value</th>
                <th>Strength*</th>
                <th>Review Status</th>
                <th>Investigator Decision</th>
              </tr>
            </thead>
            <tbody>
              {rels.map((r) => (
                <tr key={r.id}>
                  <td><StatusBadge value={r.match_type} /></td>
                  <td style={{ fontSize: 12 }}>
                    <div><strong>A:</strong> {r.source_account}</div>
                    <div><strong>B:</strong> {r.target_account}</div>
                  </td>
                  <td>
                    <div style={{ fontSize: 11, color: "#64748b" }}>{humanize(r.shared_id_type)}</div>
                    <div className="mono" style={{ fontWeight: 600 }}>{r.shared_value}</div>
                  </td>
                  <td className="mono">{Math.round(r.strength_score * 100)}%</td>
                  <td>
                    <StatusBadge value={r.review_status} />
                    {r.reviewed_by && <div style={{ fontSize: 10.5, color: "#64748b", marginTop: 2 }}>{r.reviewed_by}</div>}
                  </td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <button
                      className="btn btn-sm"
                      style={{ marginRight: 4 }}
                      onClick={() =>
                        setExplain({
                          title: `${humanize(r.match_type)} (${r.shared_value})`,
                          verification_status: r.review_status,
                          confidence: r.strength_score,
                          explanation: r.explanation,
                          caveat: r.caveat_note,
                          source_excerpt: r.supporting_messages?.map((m: any) => `[${m.sender_handle}] ${m.content}`).join("  |  "),
                        })
                      }
                    >
                      Why?
                    </button>
                    <button className="btn btn-sm btn-ok" style={{ marginRight: 4 }} onClick={() => decide(r.id, "approved")} title="Approve Lead">
                      <Check size={12} />
                    </button>
                    <button className="btn btn-sm" style={{ marginRight: 4 }} onClick={() => decide(r.id, "needs_review")} title="Mark Further Review">
                      <HelpCircle size={12} />
                    </button>
                    <button className="btn btn-sm btn-danger" onClick={() => decide(r.id, "rejected")} title="Reject Match">
                      <X size={12} />
                    </button>
                  </td>
                </tr>
              ))}
              {!rels.length && (
                <tr><td colSpan={6} className="empty-state">No correlation signals detected for this filter.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <AiExplanationPanel item={explain} onClose={() => setExplain(null)} />
    </div>
  );
}
