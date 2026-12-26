import React, { useEffect, useState } from "react";
import { Check, X } from "lucide-react";
import { apiRequest, humanize } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export function FraudAnalysis() {
  const [findings, setFindings] = useState<any[]>([]);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      setFindings(await apiRequest("/api/fraud-findings"));
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const decide = async (id: string, status: "verified" | "rejected") => {
    try {
      await apiRequest(`/api/fraud-findings/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div>
      {error && <div className="notice notice-danger">{error}</div>}
      <div className="notice notice-warn">
        <span>
          <strong>Evidence-Backed Pattern Classification:</strong> Covers online investment fraud, fake employment schemes,
          task-based fraud, fraudulent e-commerce, customer-care impersonation, and loan/financial-service fraud.
          Every classification requires human investigator verification.
        </span>
      </div>

      {findings.map((f) => (
        <div key={f.id} className="card" style={{ borderLeft: "4px solid #1B4D89" }}>
          <div className="card-header" style={{ flexWrap: "wrap" }}>
            <div>
              <h3 className="card-title">{f.title}</h3>
              <div style={{ fontSize: 11.5, color: "#64748b", marginTop: 2 }}>
                Account: <strong>{f.account_handle}</strong> ({f.platform_name}) • Category: {humanize(f.pattern_category)}
              </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <span className="badge badge-neutral">Indicator: {Math.round(f.confidence * 100)}%</span>
              <StatusBadge value={f.verification_status} />
              <button className="btn btn-sm btn-ok" onClick={() => decide(f.id, "verified")}><Check size={12} /> Verify</button>
              <button className="btn btn-sm btn-danger" onClick={() => decide(f.id, "rejected")}><X size={12} /> Reject</button>
            </div>
          </div>
          <div className="card-body" style={{ fontSize: 12.2 }}>
            <p style={{ marginTop: 0 }}>{f.explanation}</p>

            <div className="grid-2" style={{ gap: 12 }}>
              <div>
                <strong>Repeated Narratives / Pressure Tactics:</strong>
                <ul style={{ margin: "4px 0 8px", paddingLeft: 18 }}>
                  {f.repeated_narratives.length ? f.repeated_narratives.map((n: string, i: number) => <li key={i}>{n}</li>) : <li style={{ color: "#64748b" }}>None flagged</li>}
                </ul>
                {f.claim_changes.length > 0 && (
                  <>
                    <strong>Changes in Claims:</strong>
                    <ul style={{ margin: "4px 0 0", paddingLeft: 18, color: "#b91c1c" }}>
                      {f.claim_changes.map((c: string, i: number) => <li key={i}>{c}</li>)}
                    </ul>
                  </>
                )}
              </div>
              <div>
                <strong>Flagged Payment Requests:</strong>
                <ul style={{ margin: "4px 0 8px", paddingLeft: 18 }}>
                  {f.payment_requests.length ? f.payment_requests.map((p: any, i: number) => (
                    <li key={i} className="mono" style={{ fontSize: 11 }}>{p.excerpt}</li>
                  )) : <li style={{ color: "#64748b" }}>None detected</li>}
                </ul>
              </div>
            </div>

            {f.supporting_messages.length > 0 && (
              <div style={{ marginTop: 8, background: "#f8fafc", border: "1px solid #d7dfe9", borderRadius: 6, padding: 10 }}>
                <strong style={{ fontSize: 11, color: "#475569" }}>SUPPORTING ORIGINAL MESSAGES ({f.supporting_messages.length})</strong>
                {f.supporting_messages.map((m: any) => (
                  <div key={m.id} style={{ fontSize: 11.8, marginTop: 5, borderTop: "1px solid #e2e8f0", paddingTop: 4 }}>
                    <strong>{m.sender_handle}:</strong> "{m.content}"
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ))}
      {!findings.length && <div className="empty-state">No fraud-pattern findings detected yet.</div>}
    </div>
  );
}
