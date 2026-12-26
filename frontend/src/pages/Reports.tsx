import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { apiRequest, downloadAuthenticatedFile, formatTime } from "../api";

export function Reports() {
  const [cases, setCases] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [caseId, setCaseId] = useState("");
  const [format, setFormat] = useState<"pdf" | "csv" | "xlsx">("pdf");
  const [remarks, setRemarks] = useState("");
  const [followup, setFollowup] = useState("");
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const load = async () => {
    try {
      const [c, r] = await Promise.all([apiRequest("/api/cases"), apiRequest("/api/reports")]);
      setCases(c);
      setReports(r);
      if (!caseId && c.length) setCaseId(c[0].id);
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const generate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!caseId) return;
    setGenerating(true);
    setError("");
    setInfo("");
    try {
      const r = await apiRequest("/api/reports/generate", {
        method: "POST",
        body: JSON.stringify({
          case_id: caseId,
          format,
          investigator_remarks: remarks,
          recommended_followup: followup,
        }),
      });
      setInfo(`Generated ${r.report_ref} (${r.format.toUpperCase()}, ${r.file_size_bytes} bytes) with SHA-256 hash recorded.`);
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div>
      {error && <div className="notice notice-danger">{error}</div>}
      {info && <div className="notice notice-ok">{info}</div>}

      <div className="card" style={{ borderTop: "3px solid #0A1D37" }}>
        <div className="card-header">
          <h3 className="card-title"><FileText size={15} color="#1B4D89" /> Generate Evidence-Linked Investigation Report</h3>
        </div>
        <form onSubmit={generate} className="card-body">
          <p style={{ marginTop: 0, fontSize: 12, color: "#475569" }}>
            PDF reports contain all 12 mandatory sections generated dynamically from live database records: Case Info, Platforms,
            Accounts, Summaries, Timeline, Extracted Identifiers, Cross-Platform Matches, Fraud Patterns, Evidence Refs (SHA-256),
            Unverified Information, Investigator Remarks, and Recommended Follow-Up.
          </p>
          <div className="grid-2">
            <div className="field">
              <label>Select Investigation Case</label>
              <select className="select" value={caseId} onChange={(e) => setCaseId(e.target.value)} required>
                {cases.map((c) => <option key={c.id} value={c.id}>{c.case_ref} — {c.title}</option>)}
              </select>
            </div>
            <div className="field">
              <label>Export Format</label>
              <select className="select" value={format} onChange={(e) => setFormat(e.target.value as any)}>
                <option value="pdf">PDF — Formal Investigation Report (12 Sections)</option>
                <option value="xlsx">XLSX — Multi-Sheet Analysis Workbook</option>
                <option value="csv">CSV — Flat Evidence &amp; Intelligence Export</option>
              </select>
            </div>
          </div>
          <div className="grid-2">
            <div className="field">
              <label>Investigator Remarks</label>
              <textarea className="textarea" rows={3} value={remarks} onChange={(e) => setRemarks(e.target.value)} placeholder="Summarize verified findings, caveats, and supervisory decisions…" />
            </div>
            <div className="field">
              <label>Recommended Investigative Follow-Up</label>
              <textarea className="textarea" rows={3} value={followup} onChange={(e) => setFollowup(e.target.value)} placeholder="Optional custom follow-up (defaults to standard lawful verification steps)…" />
            </div>
          </div>
          <div style={{ display: "flex", justifyContent: "flex-end" }}>
            <button type="submit" className="btn btn-primary" disabled={generating || !caseId}>
              {format === "pdf" ? <FileText size={14} /> : <FileSpreadsheet size={14} />}
              {generating ? "Generating…" : `Generate ${format.toUpperCase()} Report`}
            </button>
          </div>
        </form>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Generated Reports Archive ({reports.length})</h3>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Report Ref</th>
                <th>Title</th>
                <th>Format</th>
                <th>Size</th>
                <th>SHA-256 Digest</th>
                <th>Generated By</th>
                <th>Download</th>
              </tr>
            </thead>
            <tbody>
              {reports.map((r) => (
                <tr key={r.id}>
                  <td className="mono"><strong>{r.report_ref}</strong></td>
                  <td>{r.title}</td>
                  <td><span className="badge badge-info">{r.format.toUpperCase()}</span></td>
                  <td className="mono">{(r.file_size_bytes / 1024).toFixed(1)} KB</td>
                  <td className="mono" style={{ fontSize: 10.8 }}>{r.sha256_hash.slice(0, 22)}…</td>
                  <td style={{ fontSize: 11.8 }}>
                    {r.generated_by}
                    <div style={{ fontSize: 10.5, color: "#64748b" }}>{formatTime(r.generated_at)}</div>
                  </td>
                  <td>
                    <button
                      className="btn btn-sm btn-primary"
                      onClick={() => downloadAuthenticatedFile(`/api/reports/${r.id}/download`, `${r.report_ref}.${r.format}`)}
                    >
                      <Download size={12} /> Download
                    </button>
                  </td>
                </tr>
              ))}
              {!reports.length && <tr><td colSpan={7} className="empty-state">No reports generated yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
