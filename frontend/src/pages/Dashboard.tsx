import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  Database,
  FileBarChart2,
  FolderPlus,
  GitBranch,
  Globe,
  MessageSquareText,
  PlugZap,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { apiRequest, formatTime, humanize } from "../api";
import { StatusBadge } from "../components/StatusBadge";

const PIE_COLORS = ["#0B2342", "#15437E", "#0E7A5F", "#D4941E", "#C81E2B", "#64748B"];

export function Dashboard({
  onNavigate,
  onOpenEmergencyHalt,
  lang = "en",
}: {
  onNavigate: (page: string) => void;
  onOpenEmergencyHalt?: () => void;
  lang?: "en" | "ta";
}) {
  const [mode, setMode] = useState<"all" | "live" | "demo">("all");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async (m = mode) => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest(`/api/dashboard?mode=${m}`);
      setData(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(mode);
  }, [mode]);

  if (loading && !data) return <div className="empty-state">Loading live dashboard metrics…</div>;
  if (error) return <div className="notice notice-danger">{error}</div>;
  if (!data) return null;

  const c = data.counts;
  const ta = lang === "ta";

  const quickTiles = [
    { id: "cases", label: ta ? "வழக்குகள்" : "Cases & Intake", sub: `${c.total_cases} total`, icon: FolderPlus, tone: "navy" },
    { id: "monitor", label: ta ? "AI கண்காணிப்பு" : "AI Monitor", sub: `${c.total_messages} msgs`, icon: MessageSquareText, tone: "blue" },
    { id: "integrations", label: ta ? "தள இணைப்புகள்" : "Platform Bridge", sub: `${c.connected_platforms} connected`, icon: PlugZap, tone: "green" },
    { id: "correlation", label: ta ? "தொடர்பு வரைபடம்" : "Relation Graph", sub: `${c.cross_platform_matches} exact`, icon: GitBranch, tone: "navy" },
    { id: "ecommerce", label: ta ? "வணிகத் தளங்கள்" : "E-Commerce Sites", sub: "NovaDeals & Apex", icon: Globe, tone: "gold" },
    { id: "evidence", label: ta ? "ஆதார மையம்" : "Evidence Vault", sub: `${c.evidence_records} SHA-256`, icon: Database, tone: "green" },
    { id: "reports", label: ta ? "அறிக்கைகள்" : "Export Reports", sub: "PDF · XLSX · CSV", icon: FileBarChart2, tone: "blue" },
    { id: "audit", label: ta ? "தணிக்கை பதிவு" : "Audit Chain", sub: "Hash verified", icon: ShieldCheck, tone: "red" },
  ];

  return (
    <div>
      {/* Kavalan-Inspired Command Hero + One-Tap Emergency AI Halt */}
      <div className="kavalan-hero-bar">
        <div>
          <h2>
            {ta ? "கட்டுப்பாட்டு மையம் — விரைவு அணுகல்" : "Command Control Centre — One-Tap Response"}
          </h2>
          <p>
            {ta
              ? "அனைத்து அங்கீகரிக்கப்பட்ட AI உரையாடல்களையும் உடனடியாக கண்காணிக்கவும் அல்லது நிறுத்தவும்."
              : "Monitor authorized engagements, trigger emergency AI pause/takeover, and jump straight to investigation tools."}
          </p>
        </div>
        {onOpenEmergencyHalt && (
          <button type="button" className="sos-circle-btn" onClick={onOpenEmergencyHalt}>
            <AlertOctagon size={18} />
            {ta ? "உடனடி AI நிறுத்தம்" : "Emergency AI Halt"}
          </button>
        )}
      </div>

      {/* Kavalan-Style One-Tap Service Tile Grid */}
      <div className="tile-grid">
        {quickTiles.map((tile) => {
          const Icon = tile.icon;
          return (
            <button key={tile.id} type="button" className="action-tile" onClick={() => onNavigate(tile.id)}>
              <div className={`tile-icon ${tile.tone}`}>
                <Icon size={20} />
              </div>
              <div className="tile-label">{tile.label}</div>
              <div className="tile-sub">{tile.sub}</div>
            </button>
          );
        })}
      </div>

      {/* Data Scope Filter */}
      <div className="toolbar" style={{ justifyContent: "space-between" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span style={{ fontSize: 12, fontWeight: 700, color: "#43556b" }}>
            {ta ? "தரவு வரம்பு:" : "Data Scope:"}
          </span>
          {(["all", "live", "demo"] as const).map((m) => (
            <button
              key={m}
              className={`btn btn-sm ${mode === m ? "btn-navy" : ""}`}
              onClick={() => setMode(m)}
            >
              {m === "all" ? (ta ? "அனைத்தும்" : "All Records") : m === "live" ? (ta ? "நேரலை" : "Live Only") : (ta ? "மாதிரி" : "Demo Only")}
            </button>
          ))}
        </div>
        <button className="btn btn-sm" onClick={() => load(mode)}>
          <RefreshCw size={13} /> {ta ? "புதுப்பிக்கவும்" : "Refresh Live Metrics"}
        </button>
      </div>

      {/* KPI Strip — 100% live DB values */}
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">{ta ? "மொத்த வழக்குகள்" : "Total Cases"}</div>
          <div className="kpi-value">{c.total_cases}</div>
          <div className="kpi-foot">{c.live_cases} live • {c.demo_cases} demo</div>
        </div>
        <div className="kpi-card ok">
          <div className="kpi-label">{ta ? "செயலில் உள்ளவை" : "Active Cases"}</div>
          <div className="kpi-value">{c.active_investigations}</div>
          <div className="kpi-foot">{c.completed_investigations} completed</div>
        </div>
        <div className="kpi-card ok">
          <div className="kpi-label">{ta ? "இணைந்த தளங்கள்" : "Connected Platforms"}</div>
          <div className="kpi-value">{c.connected_platforms}</div>
          <div className="kpi-foot">{c.total_messages} messages logged</div>
        </div>
        <div className="kpi-card warn">
          <div className="kpi-label">{ta ? "கட்டுப்பாடுகள்" : "Integration Limits"}</div>
          <div className="kpi-value">{c.integration_issues}</div>
          <div className="kpi-foot">Pending / restricted / tier</div>
        </div>
        <div className="kpi-card danger">
          <div className="kpi-label">{ta ? "ஒப்புதல் நிலுவை" : "Pending Approvals"}</div>
          <div className="kpi-value">{c.pending_approvals}</div>
          <div className="kpi-foot">Investigator action required</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{ta ? "அடையாளங்கள்" : "Extracted IDs"}</div>
          <div className="kpi-value">{c.extracted_identifiers}</div>
          <div className="kpi-foot">{c.cross_platform_matches} exact matches</div>
        </div>
        <div className="kpi-card ok">
          <div className="kpi-label">{ta ? "ஆதாரப் பதிவுகள்" : "Preserved Evidence"}</div>
          <div className="kpi-value">{c.evidence_records}</div>
          <div className="kpi-foot">SHA-256 locked</div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">{ta ? "பிரித்தெடுக்கப்பட்ட தரவுகள்" : "Extracted Intelligence Breakdown"}</h3>
            <button className="btn btn-sm" onClick={() => onNavigate("extraction")}>View All</button>
          </div>
          <div className="card-body" style={{ height: 270 }}>
            {data.intelligence_breakdown.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.intelligence_breakdown.slice(0, 8)} margin={{ top: 8, right: 12, left: -14, bottom: 26 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="type" tick={{ fontSize: 10.5, fill: "#43556b" }} angle={-20} textAnchor="end" interval={0} tickFormatter={humanize} />
                  <YAxis tick={{ fontSize: 11, fill: "#43556b" }} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#15437E" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-state">No identifiers extracted for this filter.</div>
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">{ta ? "மோசடி முறைகள் (ஆய்வுக் குறிப்புகள்)" : "Fraud-Pattern Classifications (Leads)"}</h3>
            <button className="btn btn-sm" onClick={() => onNavigate("fraud")}>Inspect Patterns</button>
          </div>
          <div className="card-body" style={{ height: 270, display: "flex", alignItems: "center" }}>
            {data.fraud_patterns.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.fraud_patterns}
                    dataKey="count"
                    nameKey="category"
                    cx="45%"
                    cy="50%"
                    innerRadius={48}
                    outerRadius={86}
                    paddingAngle={2}
                    isAnimationActive={false}
                  >
                    {data.fraud_patterns.map((_: any, idx: number) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(val: any, name: any) => [val, humanize(name)]} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-state" style={{ width: "100%" }}>No fraud-pattern findings for this filter.</div>
            )}
            <div style={{ minWidth: 165, fontSize: 11.5 }}>
              {data.fraud_patterns.map((fp: any, idx: number) => (
                <div key={fp.category} style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 6 }}>
                  <span style={{ width: 9, height: 9, borderRadius: 2, background: PIE_COLORS[idx % PIE_COLORS.length], display: "inline-block" }} />
                  <span>{humanize(fp.category)}: <strong>{fp.count}</strong></span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Platform Health & Recent Activity */}
      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title"><Activity size={15} color="#15437E" /> Integration Health Overview</h3>
            <button className="btn btn-sm" onClick={() => onNavigate("integrations")}>Manage</button>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Platform</th>
                  <th>Status</th>
                  <th>Mode</th>
                  <th>In / Out</th>
                </tr>
              </thead>
              <tbody>
                {data.platform_health.map((p: any) => (
                  <tr key={p.platform_key}>
                    <td><strong>{p.display_name}</strong></td>
                    <td><StatusBadge value={p.status} /></td>
                    <td style={{ fontSize: 11.5, color: "#43556b" }}>{humanize(p.connector_type)}</td>
                    <td className="mono">{p.messages_received} / {p.messages_sent}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title"><ShieldAlert size={15} color="#C81E2B" /> Recent AI Actions &amp; Guardrails</h3>
            <button className="btn btn-sm" onClick={() => onNavigate("monitor")}>AI Monitor</button>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Summary</th>
                  <th>Boundary</th>
                </tr>
              </thead>
              <tbody>
                {data.recent_ai_actions.length ? data.recent_ai_actions.map((a: any) => (
                  <tr key={a.id}>
                    <td style={{ whiteSpace: "nowrap" }}>
                      <strong>{humanize(a.action_type)}</strong>
                      <div style={{ fontSize: 10.5, color: "#64748b" }}>{formatTime(a.created_at)}</div>
                    </td>
                    <td style={{ fontSize: 12 }}>{a.summary}</td>
                    <td><StatusBadge value={a.boundary_check} /></td>
                  </tr>
                )) : (
                  <tr><td colSpan={3} className="empty-state">No recent AI actions recorded.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Recent Case Activity */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title"><AlertTriangle size={15} color="#D4941E" /> Recent Investigation Activity</h3>
          <button className="btn btn-sm" onClick={() => onNavigate("cases")}>Open Cases</button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Event</th>
                <th>Summary</th>
                <th>Actor</th>
              </tr>
            </thead>
            <tbody>
              {data.recent_activity.length ? data.recent_activity.map((ev: any) => (
                <tr key={ev.id}>
                  <td className="mono" style={{ whiteSpace: "nowrap" }}>{formatTime(ev.created_at)}</td>
                  <td><StatusBadge value={ev.type} /></td>
                  <td>{ev.summary}</td>
                  <td style={{ fontSize: 12, color: "#43556b" }}>{ev.actor}</td>
                </tr>
              )) : (
                <tr><td colSpan={4} className="empty-state">No activity recorded yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
