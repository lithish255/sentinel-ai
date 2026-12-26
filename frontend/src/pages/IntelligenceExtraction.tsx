import React, { useEffect, useState } from "react";
import { Check, Eye, X } from "lucide-react";
import { apiRequest, humanize } from "../api";
import { AiExplanationPanel, ExplanationItem } from "../components/AiExplanationPanel";
import { StatusBadge } from "../components/StatusBadge";

export function IntelligenceExtraction() {
  const [items, setItems] = useState<any[]>([]);
  const [idType, setIdType] = useState("");
  const [classification, setClassification] = useState("");
  const [explain, setExplain] = useState<ExplanationItem | null>(null);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const qs = new URLSearchParams();
      if (idType) qs.set("id_type", idType);
      if (classification) qs.set("classification", classification);
      setItems(await apiRequest(`/api/identifiers?${qs.toString()}`));
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, [idType, classification]);

  const review = async (id: string, status: "verified" | "rejected") => {
    try {
      await apiRequest(`/api/identifiers/${id}`, {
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

      <div className="notice notice-info">
        <span>
          <strong>Three-Class Evidentiary Taxonomy:</strong> Every extracted item is strictly linked to its original supporting
          message and classified as <em>Directly Observed Identifier</em>, <em>Unverified Claim</em>, or <em>AI-Generated Inference</em>.
          Confidence percentages guide review priority only — they are never proof.
        </span>
      </div>

      <div className="toolbar">
        <select className="select" style={{ width: 190 }} value={idType} onChange={(e) => setIdType(e.target.value)}>
          <option value="">All Identifier Types</option>
          <option value="upi_id">UPI ID</option>
          <option value="phone">Phone Number</option>
          <option value="email">Email Address</option>
          <option value="whatsapp_id">WhatsApp ID</option>
          <option value="telegram_id">Telegram ID</option>
          <option value="username">Username / @handle</option>
          <option value="url">Website URL</option>
          <option value="domain">Domain Name</option>
          <option value="name_alias">Name / Alias</option>
          <option value="geo_claim">Geo Claim</option>
          <option value="organisation">Organisation</option>
        </select>
        <select className="select" style={{ width: 210 }} value={classification} onChange={(e) => setClassification(e.target.value)}>
          <option value="">All Classifications</option>
          <option value="directly_observed">Directly Observed</option>
          <option value="unverified_claim">Unverified Claim</option>
          <option value="ai_inference">AI-Generated Inference</option>
        </select>
        <span style={{ fontSize: 12, color: "#64748b", marginLeft: "auto" }}>
          Showing <strong>{items.length}</strong> extracted identifier(s)
        </span>
      </div>

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Type</th>
                <th>Extracted Value</th>
                <th>Platform</th>
                <th>Classification</th>
                <th>Conf.*</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((it) => (
                <tr key={it.id}>
                  <td><strong>{humanize(it.id_type)}</strong></td>
                  <td className="mono" style={{ fontWeight: 600 }}>{it.value}</td>
                  <td>{humanize(it.platform_key)}</td>
                  <td><StatusBadge value={it.classification} /></td>
                  <td className="mono">{Math.round(it.confidence * 100)}%</td>
                  <td><StatusBadge value={it.verification_status} /></td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <button
                      className="btn btn-sm"
                      style={{ marginRight: 4 }}
                      onClick={() =>
                        setExplain({
                          title: `${humanize(it.id_type)}: ${it.value}`,
                          classification: it.classification,
                          confidence: it.confidence,
                          verification_status: it.verification_status,
                          explanation: it.explanation,
                          source_excerpt: it.original_message || it.source_excerpt,
                          source_sender: it.original_sender,
                          message_id: it.message_id,
                          caveat:
                            it.classification === "unverified_claim"
                              ? "Self-disclosed claims (names, cities, organisations) are easily fabricated and require independent corroboration."
                              : "Confidence indicator assists review prioritization only and does not constitute proof.",
                        })
                      }
                    >
                      <Eye size={12} /> Explain
                    </button>
                    <button className="btn btn-sm btn-ok" style={{ marginRight: 4 }} onClick={() => review(it.id, "verified")} title="Mark Verified">
                      <Check size={12} />
                    </button>
                    <button className="btn btn-sm btn-danger" onClick={() => review(it.id, "rejected")} title="Reject Finding">
                      <X size={12} />
                    </button>
                  </td>
                </tr>
              ))}
              {!items.length && (
                <tr><td colSpan={7} className="empty-state">No identifiers extracted yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <AiExplanationPanel item={explain} onClose={() => setExplain(null)} />
    </div>
  );
}
