import React from "react";
import { Info, X } from "lucide-react";
import { StatusBadge } from "./StatusBadge";

export interface ExplanationItem {
  title: string;
  classification?: string;
  confidence?: number;
  verification_status?: string;
  explanation: string;
  caveat?: string;
  source_excerpt?: string;
  source_sender?: string;
  message_id?: string;
}

export function AiExplanationPanel({
  item,
  onClose,
}: {
  item: ExplanationItem | null;
  onClose: () => void;
}) {
  if (!item) return null;
  return (
    <div className="card" style={{ borderLeft: "4px solid #1B4D89", marginTop: 14 }}>
      <div className="card-header">
        <h4 className="card-title">
          <Info size={15} color="#1B4D89" /> AI Explanation Panel — {item.title}
        </h4>
        <button className="btn btn-sm" onClick={onClose}>
          <X size={13} /> Close
        </button>
      </div>
      <div className="card-body">
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
          {item.classification && <StatusBadge value={item.classification} />}
          {item.verification_status && <StatusBadge value={item.verification_status} />}
          {typeof item.confidence === "number" && (
            <span className="badge badge-neutral">
              Confidence Indicator: {Math.round(item.confidence * 100)}% (NOT proof)
            </span>
          )}
        </div>
        <p style={{ margin: "0 0 10px" }}>
          <strong>Why detected:</strong> {item.explanation}
        </p>
        {item.caveat && (
          <div className="notice notice-warn" style={{ marginBottom: 10 }}>
            <span><strong>Investigative Caveat:</strong> {item.caveat}</span>
          </div>
        )}
        {(item.source_excerpt || item.message_id) && (
          <div
            style={{
              background: "#f8fafc",
              border: "1px solid #d7dfe9",
              borderRadius: 6,
              padding: "10px 12px",
            }}
          >
            <div style={{ fontSize: 11, fontWeight: 600, color: "#475569", marginBottom: 4 }}>
              LINKED ORIGINAL SOURCE RECORD
              {item.source_sender ? ` — ${item.source_sender}` : ""}
              {item.message_id ? ` (Msg ID: ${item.message_id.slice(0, 12)})` : ""}
            </div>
            <div style={{ fontSize: 12.6, color: "#102033" }}>
              "{item.source_excerpt || "See linked conversation message record."}"
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
