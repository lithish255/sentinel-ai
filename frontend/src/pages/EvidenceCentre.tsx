import React, { useEffect, useState } from "react";
import { Download, Lock, ShieldCheck, Upload } from "lucide-react";
import { apiRequest, downloadAuthenticatedFile, formatTime, humanize } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export function EvidenceCentre() {
  const [records, setRecords] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [verifyResult, setVerifyResult] = useState<any>(null);
  const [uploadRes, setUploadRes] = useState<any>(null);
  const [expectedHash, setExpectedHash] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    try {
      setRecords(await apiRequest("/api/evidence"));
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const verifyRecord = async (id: string) => {
    setError("");
    try {
      const res = await apiRequest(`/api/evidence/${id}/verify`, { method: "POST" });
      setVerifyResult(res);
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleUploadVerify = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const input = e.currentTarget.elements.namedItem("evFile") as HTMLInputElement;
    if (!input.files?.length) return;
    setError("");
    const fd = new FormData();
    fd.append("file", input.files[0]);
    try {
      const res = await apiRequest(
        `/api/evidence/verify-upload?expected_sha256=${encodeURIComponent(expectedHash)}`,
        { method: "POST", body: fd }
      );
      setUploadRes(res);
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div>
      {error && <div className="notice notice-danger">{error}</div>}

      <div className="notice notice-info">
        <Lock size={16} />
        <span>
          <strong>Chain of Integrity:</strong> Original records are locked and stored strictly separately from AI summaries.
          Every evidence item and exported bundle is protected with cryptographic <strong>SHA-256</strong> hashing.
        </span>
      </div>

      {/* Evidence Verification Upload Tool */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title"><Upload size={15} color="#1B4D89" /> Exported-File SHA-256 Verification Screen</h3>
        </div>
        <form onSubmit={handleUploadVerify} className="card-body">
          <div className="grid-2" style={{ alignItems: "end" }}>
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Upload Exported Evidence / Report File</label>
              <input name="evFile" type="file" className="input" required />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Expected SHA-256 Hash (Optional)</label>
              <div style={{ display: "flex", gap: 8 }}>
                <input
                  className="input mono"
                  placeholder="Paste SHA-256 hex digest to compare…"
                  value={expectedHash}
                  onChange={(e) => setExpectedHash(e.target.value)}
                />
                <button type="submit" className="btn btn-primary" style={{ whiteSpace: "nowrap" }}>Verify Hash</button>
              </div>
            </div>
          </div>
          {uploadRes && (
            <div className={`notice ${uploadRes.matches_expected === false ? "notice-danger" : "notice-ok"}`} style={{ marginTop: 12, marginBottom: 0, flexDirection: "column" }}>
              <div><strong>File:</strong> {uploadRes.filename} ({uploadRes.size_bytes} bytes)</div>
              <div className="mono" style={{ fontSize: 11, wordBreak: "break-all" }}>Computed SHA-256: {uploadRes.computed_sha256}</div>
              {uploadRes.matched_evidence_ref && <div>Matched Stored Evidence Ref: <strong>{uploadRes.matched_evidence_ref}</strong></div>}
              {uploadRes.matched_report_ref && <div>Matched Generated Report Ref: <strong>{uploadRes.matched_report_ref}</strong></div>}
              {uploadRes.matches_expected !== null && (
                <div>Expected Hash Match: <strong>{uploadRes.matches_expected ? "EXACT MATCH (INTACT)" : "MISMATCH (TAMPERED/DIFFERENT)"}</strong></div>
              )}
            </div>
          )}
        </form>
      </div>

      {verifyResult && (
        <div className={`notice ${verifyResult.status === "verified_intact" ? "notice-ok" : "notice-danger"}`} style={{ flexDirection: "column" }}>
          <strong>Re-Verification Result for {verifyResult.evidence_ref}: {verifyResult.status.toUpperCase()}</strong>
          <div className="mono" style={{ fontSize: 11, wordBreak: "break-all" }}>
            Stored: {verifyResult.stored_sha256}<br />
            DB Recomputed: {verifyResult.db_recomputed_sha256} ({verifyResult.db_intact ? "OK" : "FAIL"})<br />
            Disk Recomputed: {verifyResult.file_recomputed_sha256 || "N/A"} ({verifyResult.file_intact ? "OK" : "FAIL"})
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Preserved Digital Evidence Repository ({records.length})</h3>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Evidence Ref</th>
                <th>Type &amp; Platform</th>
                <th>Title</th>
                <th>SHA-256 Hash</th>
                <th>Integrity</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {records.map((r) => (
                <tr key={r.id}>
                  <td className="mono">
                    <strong>{r.evidence_ref}</strong>
                    <div style={{ fontSize: 10.2, color: "#64748b" }}>{formatTime(r.created_at)}</div>
                  </td>
                  <td>
                    <div>{humanize(r.source_type)}</div>
                    <div style={{ fontSize: 10.8, color: "#64748b" }}>{humanize(r.platform_key)}</div>
                  </td>
                  <td>
                    <div style={{ maxWidth: 210 }}>{r.title}</div>
                    {r.is_demo && <span className="badge badge-warn">Demo</span>}
                  </td>
                  <td className="mono" style={{ fontSize: 10.4, whiteSpace: "nowrap" }}>{r.sha256_hash.slice(0, 14)}…</td>
                  <td><StatusBadge value={r.verification_status} /></td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <button className="btn btn-sm" style={{ marginRight: 4 }} onClick={() => setSelected(r)}>Inspect</button>
                    <button className="btn btn-sm btn-ok" style={{ marginRight: 4 }} onClick={() => verifyRecord(r.id)}>
                      <ShieldCheck size={12} /> Verify
                    </button>
                    <button className="btn btn-sm" onClick={() => downloadAuthenticatedFile(`/api/evidence/${r.id}/export`, `${r.evidence_ref}.json`)}>
                      <Download size={12} />
                    </button>
                  </td>
                </tr>
              ))}
              {!records.length && <tr><td colSpan={6} className="empty-state">No evidence records preserved yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      {selected && (
        <div className="card" style={{ borderLeft: "4px solid #0A1D37" }}>
          <div className="card-header">
            <h3 className="card-title">Evidence Record Detail — {selected.evidence_ref}</h3>
            <button className="btn btn-sm" onClick={() => setSelected(null)}>Close</button>
          </div>
          <div className="card-body">
            <div className="grid-2">
              <div>
                <h4 style={{ margin: "0 0 6px", fontSize: 12 }}>Immutable Original Record (Locked)</h4>
                <pre className="mono" style={{ background: "#f8fafc", border: "1px solid #d7dfe9", borderRadius: 6, padding: 10, maxHeight: 260, overflow: "auto", fontSize: 11 }}>
                  {JSON.stringify(selected.original_payload, null, 2)}
                </pre>
              </div>
              <div>
                <h4 style={{ margin: "0 0 6px", fontSize: 12 }}>Separate AI Annotation (Non-Evidentiary)</h4>
                <div className="notice notice-info">{selected.ai_summary || "No AI summary attached."}</div>
                <div className="mono" style={{ fontSize: 11, wordBreak: "break-all" }}>
                  <strong>SHA-256:</strong> {selected.sha256_hash}
                </div>
                <div style={{ fontSize: 11.8, color: "#475569", marginTop: 6 }}>
                  Preserved by: {selected.preserved_by} • Last verified: {formatTime(selected.last_verified_at)}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
