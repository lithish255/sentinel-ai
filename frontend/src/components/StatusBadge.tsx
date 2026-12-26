import React from "react";
import { humanize } from "../api";

const STATUS_CLASS: Record<string, string> = {
  // General & Case
  active: "badge-ok",
  completed: "badge-info",
  closed: "badge-neutral",
  pending_approval: "badge-warn",
  pending: "badge-warn",
  draft: "badge-neutral",
  paused: "badge-warn",
  terminated: "badge-danger",

  // Platform Health
  connected: "badge-ok",
  pending_authorization: "badge-warn",
  restricted: "badge-warn",
  failed: "badge-danger",
  unsupported: "badge-neutral",
  unreachable: "badge-danger",
  analyzed: "badge-ok",

  // Verification & Taxonomy
  directly_observed: "badge-ok",
  observed: "badge-ok",
  verified: "badge-ok",
  investigator_verified: "badge-ok",
  verified_intact: "badge-ok",
  approved: "badge-ok",
  passed: "badge-ok",
  executed: "badge-ok",

  ai_suggested: "badge-info",
  ai_inference: "badge-info",
  unverified_claim: "badge-warn",
  unverified_lead: "badge-warn",
  needs_review: "badge-warn",
  under_review: "badge-warn",
  weak_similarity: "badge-warn",
  exact_match: "badge-navy",

  rejected: "badge-danger",
  dismissed: "badge-danger",
  conflict: "badge-danger",
  tampered: "badge-danger",
  blocked: "badge-danger",
  escalated: "badge-danger",

  // Priority / Risk
  low: "badge-neutral",
  medium: "badge-info",
  high: "badge-warn",
  critical: "badge-danger",

  // Conversation Modes
  ai_auto: "badge-info",
  ai_supervised: "badge-warn",
  manual_takeover: "badge-ok",
};

export function StatusBadge({ value, label }: { value: string; label?: string }) {
  const key = (value || "").toLowerCase();
  const cls = STATUS_CLASS[key] || "badge-neutral";
  return <span className={`badge ${cls}`}>{label || humanize(value)}</span>;
}
