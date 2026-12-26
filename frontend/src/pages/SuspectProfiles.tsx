import React, { useEffect, useState } from "react";
import { Check, UserX } from "lucide-react";
import { apiRequest, humanize } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export function SuspectProfiles() {
  const [profiles, setProfiles] = useState<any[]>([]);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      setProfiles(await apiRequest("/api/profiles"));
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const updateStatus = async (id: string, status: string) => {
    try {
      await apiRequest(`/api/profiles/${id}`, {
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
          <strong>Legal &amp; Ethical Framing:</strong> Profiles below represent structured <strong>investigative leads</strong> aggregated
          from authorized conversations — NOT proven real-world identities.
        </span>
      </div>

      <div className="grid-2">
        {profiles.map((p) => (
          <div key={p.id} className="card" style={{ borderTop: "3px solid #1B4D89" }}>
            <div className="card-header">
              <div>
                <h3 className="card-title">{p.account_identifier}</h3>
                <div style={{ fontSize: 11.4, color: "#64748b" }}>
                  Platform: <strong>{humanize(p.platform_key)}</strong> • Category: {humanize(p.possible_fraud_category)}
                </div>
              </div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                <StatusBadge value={p.risk_indicator} label={`Risk: ${p.risk_indicator}`} />
                <StatusBadge value={p.verification_status} />
              </div>
            </div>
            <div className="card-body" style={{ fontSize: 12.2 }}>
              <div className="grid-2" style={{ gap: 10, marginBottom: 10 }}>
                <div>
                  <strong>Disclosed Names/Aliases (Unverified):</strong>
                  <div style={{ color: "#334155" }}>{p.disclosed_names.join(", ") || "None"}</div>
                </div>
                <div>
                  <strong>Payment Identifiers:</strong>
                  <div className="mono" style={{ color: "#b45309", fontWeight: 600 }}>{p.payment_identifiers.join(", ") || "None"}</div>
                </div>
              </div>
              <div style={{ marginBottom: 8 }}>
                <strong>Contact Identifiers:</strong>
                <div className="mono" style={{ color: "#334155", fontSize: 11.2 }}>{p.contact_identifiers.join(" | ") || "None"}</div>
              </div>
              <div style={{ marginBottom: 8 }}>
                <strong>Associated Websites:</strong>
                <div className="mono" style={{ color: "#1b4d89", fontSize: 11.2 }}>{p.associated_websites.join(" | ") || "None"}</div>
              </div>
              <div style={{ marginBottom: 8 }}>
                <strong>Cross-Platform Matches (Leads):</strong>
                <ul style={{ margin: "3px 0 0", paddingLeft: 18 }}>
                  {p.cross_platform_matches.length ? p.cross_platform_matches.map((m: string, idx: number) => <li key={idx}>{m}</li>) : <li style={{ color: "#64748b" }}>None</li>}
                </ul>
              </div>
              {p.contradictions.length > 0 && (
                <div className="notice notice-danger" style={{ marginBottom: 8, padding: "7px 10px" }}>
                  <div>
                    <strong>Contradictions Observed:</strong>
                    <ul style={{ margin: "2px 0 0", paddingLeft: 18 }}>
                      {p.contradictions.map((c: string, idx: number) => <li key={idx}>{c}</li>)}
                    </ul>
                  </div>
                </div>
              )}
              <div style={{ marginBottom: 10 }}>
                <strong>Linked Evidence Refs ({p.evidence_refs.length}):</strong>
                <div className="mono" style={{ fontSize: 10.8, color: "#475569", marginTop: 2 }}>
                  {p.evidence_refs.join(", ") || "None"}
                </div>
              </div>
              <div style={{ display: "flex", gap: 6, justifyContent: "flex-end", borderTop: "1px solid #e2e8f0", paddingTop: 10 }}>
                <button className="btn btn-sm btn-ok" onClick={() => updateStatus(p.id, "investigator_verified")}>
                  <Check size={12} /> Verify Lead
                </button>
                <button className="btn btn-sm" onClick={() => updateStatus(p.id, "under_review")}>Mark Review</button>
                <button className="btn btn-sm btn-danger" onClick={() => updateStatus(p.id, "dismissed")}>
                  <UserX size={12} /> Dismiss
                </button>
              </div>
            </div>
          </div>
        ))}
        {!profiles.length && <div className="empty-state">No suspect account profiles generated yet.</div>}
      </div>
    </div>
  );
}
