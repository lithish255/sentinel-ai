import React, { useEffect, useState } from "react";
import { Capacitor } from "@capacitor/core";
import { App as CapApp } from "@capacitor/app";
import { StatusBar, Style } from "@capacitor/status-bar";
import {
  AlertOctagon,
  AlertTriangle,
  ClipboardList,
  Database,
  FileBarChart2,
  FolderKanban,
  GitBranch,
  Globe,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Pause,
  PlugZap,
  ScanSearch,
  Settings,
  ShieldAlert,
  UserCircle2,
  WifiOff,
  X,
} from "lucide-react";
import { apiRequest, AuthUser, clearAuth, getStoredUser, getToken } from "./api";
import { BrandMark } from "./components/BrandMark";
import { StatusBadge } from "./components/StatusBadge";
import { AuditLogs } from "./pages/AuditLogs";
import { Cases } from "./pages/Cases";
import { ConversationMonitor } from "./pages/ConversationMonitor";
import { Correlation } from "./pages/Correlation";
import { Dashboard } from "./pages/Dashboard";
import { Ecommerce } from "./pages/Ecommerce";
import { EvidenceCentre } from "./pages/EvidenceCentre";
import { FraudAnalysis } from "./pages/FraudAnalysis";
import { Integrations } from "./pages/Integrations";
import { IntelligenceExtraction } from "./pages/IntelligenceExtraction";
import { Login } from "./pages/Login";
import { Reports } from "./pages/Reports";
import { SettingsAdmin } from "./pages/SettingsAdmin";
import { SuspectProfiles } from "./pages/SuspectProfiles";

const NAV_GROUPS = [
  {
    label: "Command & Cases",
    labelTa: "கட்டளை & வழக்குகள்",
    items: [
      { id: "dashboard", title: "Dashboard", titleTa: "கட்டுப்பாட்டு மையம்", icon: LayoutDashboard },
      { id: "cases", title: "Investigation Cases", titleTa: "வழக்குகள்", icon: FolderKanban },
      { id: "monitor", title: "AI Conversation Monitor", titleTa: "AI கண்காணிப்பு", icon: MessageSquareText },
      { id: "integrations", title: "Platform Integrations", titleTa: "தள இணைப்புகள்", icon: PlugZap },
    ],
  },
  {
    label: "Intelligence & Analysis",
    labelTa: "நுண்ணறிவு & பகுப்பாய்வு",
    items: [
      { id: "extraction", title: "Intelligence Extraction", titleTa: "தரவு பிரித்தெடுத்தல்", icon: ScanSearch },
      { id: "correlation", title: "Cross-Platform Correlation", titleTa: "தொடர்பு வரைபடம்", icon: GitBranch },
      { id: "ecommerce", title: "E-Commerce Analysis", titleTa: "வணிகத் தள ஆய்வு", icon: Globe },
      { id: "profiles", title: "Suspect Account Profiles", titleTa: "சந்தேக கணக்குகள்", icon: UserCircle2 },
      { id: "fraud", title: "Fraud Pattern Analysis", titleTa: "மோசடி முறைகள்", icon: ShieldAlert },
    ],
  },
  {
    label: "Evidence & Governance",
    labelTa: "ஆதாரம் & நிர்வாகம்",
    items: [
      { id: "evidence", title: "Digital Evidence Centre", titleTa: "ஆதார மையம்", icon: Database },
      { id: "reports", title: "Investigation Reports", titleTa: "அறிக்கைகள்", icon: FileBarChart2 },
      { id: "audit", title: "Audit Logs", titleTa: "தணிக்கை பதிவு", icon: ClipboardList },
      { id: "settings", title: "Settings & Administration", titleTa: "அமைப்புகள்", icon: Settings },
    ],
  },
];

const ALL_PAGES = NAV_GROUPS.flatMap((g) => g.items);

export default function App() {
  const [user, setUser] = useState<AuthUser | null>(() => (getToken() ? getStoredUser() : null));
  const [page, setPage] = useState("dashboard");
  const [lang, setLang] = useState<"en" | "ta">("en");
  const [filterCaseId, setFilterCaseId] = useState<string | undefined>(undefined);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  // Kavalan-inspired Emergency AI Halt / Quick Escalation Modal
  const [sosOpen, setSosOpen] = useState(false);
  const [sosConvs, setSosConvs] = useState<any[]>([]);
  const [sosMsg, setSosMsg] = useState("");
  const [isOnline, setIsOnline] = useState<boolean>(() => navigator.onLine);

  useEffect(() => {
    const onLogout = () => setUser(null);
    const onOnline = () => setIsOnline(true);
    const onOffline = () => setIsOnline(false);
    window.addEventListener("sentinel:logout", onLogout);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);

    if (Capacitor.isNativePlatform()) {
      StatusBar.setBackgroundColor({ color: "#0b2342" }).catch(() => {});
      StatusBar.setStyle({ style: Style.Dark }).catch(() => {});
    }

    return () => {
      window.removeEventListener("sentinel:logout", onLogout);
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  // Android hardware back button handling
  useEffect(() => {
    if (!Capacitor.isNativePlatform()) return;
    const subPromise = CapApp.addListener("backButton", () => {
      if (sosOpen) {
        setSosOpen(false);
      } else if (sidebarOpen) {
        setSidebarOpen(false);
      } else if (page !== "dashboard") {
        setPage("dashboard");
      } else {
        CapApp.exitApp();
      }
    });
    return () => {
      subPromise.then((sub) => sub.remove()).catch(() => {});
    };
  }, [sosOpen, sidebarOpen, page]);

  const openEmergencyHalt = async () => {
    setSosOpen(true);
    setSosMsg("");
    try {
      setSosConvs(await apiRequest("/api/conversations"));
    } catch (err: any) {
      setSosMsg(err.message);
    }
  };

  const pauseThread = async (convId: string) => {
    try {
      await apiRequest(`/api/conversations/${convId}/control`, {
        method: "POST",
        body: JSON.stringify({ mode: "paused", reason: "Emergency AI Halt triggered from command console" }),
      });
      setSosMsg("Thread paused immediately and logged to hash-chained Audit Log.");
      setSosConvs(await apiRequest("/api/conversations"));
    } catch (err: any) {
      setSosMsg(err.message);
    }
  };

  const pauseAllActive = async () => {
    const active = sosConvs.filter((c) => ["ai_auto", "ai_supervised"].includes(c.mode));
    for (const cv of active) {
      await apiRequest(`/api/conversations/${cv.id}/control`, {
        method: "POST",
        body: JSON.stringify({ mode: "paused", reason: "Global Emergency AI Halt" }),
      });
    }
    setSosMsg(`Halted ${active.length} active AI thread(s) immediately.`);
    setSosConvs(await apiRequest("/api/conversations"));
  };

  if (!user) {
    return <Login onLogin={(u) => setUser(u)} />;
  }

  const currentMeta = ALL_PAGES.find((p) => p.id === page) || ALL_PAGES[0];

  const handleLogout = async () => {
    try {
      await apiRequest("/api/auth/logout", { method: "POST" });
    } catch {
      // Clear local session even if server is temporarily unreachable
    } finally {
      clearAuth();
      setUser(null);
    }
  };

  const navigate = (target: string) => {
    if (target !== "monitor") setFilterCaseId(undefined);
    setPage(target);
    setSidebarOpen(false);
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="sidebar-brand">
          <BrandMark size={34} />
          <div>
            <div className="sidebar-brand-title">SENTINEL AI</div>
            <div className="sidebar-brand-sub">
              {lang === "ta" ? "சைபர் விசாரணை மையம்" : "Cyber Investigation"}
            </div>
          </div>
        </div>

        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="nav-group-label">{lang === "ta" ? group.labelTa : group.label}</div>
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  className={`nav-item ${page === item.id ? "active" : ""}`}
                  onClick={() => navigate(item.id)}
                >
                  <Icon size={15} />
                  <span>{lang === "ta" ? item.titleTa : item.title}</span>
                </button>
              );
            })}
          </div>
        ))}

        <div className="sidebar-footer">
          <div style={{ fontWeight: 700, color: "#ffffff" }}>{user.full_name}</div>
          <div style={{ fontSize: 10.8, marginTop: 2 }}>{user.badge_number} • {user.role.toUpperCase()}</div>
          <button
            className="btn btn-sm"
            style={{ marginTop: 10, width: "100%", background: "#11315c", color: "#ffffff", borderColor: "#285085" }}
            onClick={handleLogout}
          >
            <LogOut size={12} /> {lang === "ta" ? "வெளியேறு" : "Sign Out"}
          </button>
        </div>
      </aside>

      <div className="main-area">
        <div className="kavalan-stripe" />
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 11 }}>
            <button className="mobile-menu-btn" onClick={() => setSidebarOpen(!sidebarOpen)} aria-label="Menu">
              <Menu size={18} />
            </button>
            <div>
              <h1 className="topbar-title">{lang === "ta" ? currentMeta.titleTa : currentMeta.title}</h1>
              <div className="topbar-sub">
                {lang === "ta"
                  ? "சென்டினல் AI — மனித மேற்பார்வையுடன் கூடிய இணையவழி குற்ற விசாரணை தளம்"
                  : "Sentinel AI — Human-Supervised Cybercrime Investigation & Evidence Platform"}
              </div>
            </div>
          </div>
          <div className="topbar-right">
            <div className="lang-toggle">
              <button type="button" className={lang === "en" ? "active" : ""} onClick={() => setLang("en")}>EN</button>
              <button type="button" className={lang === "ta" ? "active" : ""} onClick={() => setLang("ta")}>தமிழ்</button>
            </div>
            <button type="button" className="sos-topbar-btn" onClick={openEmergencyHalt}>
              <AlertOctagon size={14} /> {lang === "ta" ? "AI நிறுத்தம்" : "HALT AI"}
            </button>
          </div>
        </header>

        <div className="demo-strip">
          <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
            <AlertTriangle size={14} />
            <span>
              <strong>Controlled Evaluation Notice:</strong> Records marked <strong>DEMO</strong> use fictional scenarios,
              consenting test fixtures, and authorized test storefronts (NovaDeals &amp; ApexKart). Live data is separated.
            </span>
          </div>
          <span className="mono" style={{ fontSize: 10.5, whiteSpace: "nowrap" }}>SHA-256 · {user.role.toUpperCase()}</span>
        </div>

        {!isOnline && (
          <div className="notice notice-danger" style={{ margin: "12px 22px 0", alignItems: "center" }}>
            <WifiOff size={16} />
            <span>
              <strong>No Internet Connection:</strong> Sentinel AI requires an active connection to reach the cloud server. Reconnecting automatically when online.
            </span>
          </div>
        )}

        <main className="content-pad">
          {page === "dashboard" && (
            <Dashboard onNavigate={navigate} onOpenEmergencyHalt={openEmergencyHalt} lang={lang} />
          )}
          {page === "cases" && (
            <Cases
              onSelectCase={(cid) => {
                setFilterCaseId(cid);
                setPage("monitor");
              }}
            />
          )}
          {page === "monitor" && <ConversationMonitor filterCaseId={filterCaseId} />}
          {page === "integrations" && <Integrations />}
          {page === "extraction" && <IntelligenceExtraction />}
          {page === "correlation" && <Correlation />}
          {page === "ecommerce" && <Ecommerce />}
          {page === "profiles" && <SuspectProfiles />}
          {page === "evidence" && <EvidenceCentre />}
          {page === "fraud" && <FraudAnalysis />}
          {page === "reports" && <Reports />}
          {page === "audit" && <AuditLogs />}
          {page === "settings" && <SettingsAdmin currentUser={user} />}
        </main>
      </div>

      {/* Kavalan-Style Mobile Bottom Navigation */}
      <nav className="bottom-nav" aria-label="Quick Navigation">
        <button className={page === "dashboard" ? "active" : ""} onClick={() => navigate("dashboard")}>
          <LayoutDashboard size={18} />
          <span>{lang === "ta" ? "முகப்பு" : "Home"}</span>
        </button>
        <button className={page === "cases" ? "active" : ""} onClick={() => navigate("cases")}>
          <FolderKanban size={18} />
          <span>{lang === "ta" ? "வழக்கு" : "Cases"}</span>
        </button>
        <button className="sos-tab" onClick={openEmergencyHalt}>
          <AlertOctagon size={20} />
          <span>{lang === "ta" ? "நிறுத்து" : "Halt AI"}</span>
        </button>
        <button className={page === "monitor" ? "active" : ""} onClick={() => navigate("monitor")}>
          <MessageSquareText size={18} />
          <span>{lang === "ta" ? "கண்காணி" : "Monitor"}</span>
        </button>
        <button className={page === "evidence" ? "active" : ""} onClick={() => navigate("evidence")}>
          <Database size={18} />
          <span>{lang === "ta" ? "ஆதாரம்" : "Evidence"}</span>
        </button>
      </nav>

      {/* Emergency AI Halt Modal (mirrors Kavalan rapid control panel) */}
      {sosOpen && (
        <div className="modal-backdrop">
          <div className="modal-card sos-modal">
            <div className="card-header" style={{ background: "#fdebed" }}>
              <h3 className="card-title" style={{ color: "#9e1520" }}>
                <AlertOctagon size={17} color="#c81e2b" />
                {lang === "ta" ? "அவசர AI நிறுத்த கட்டுப்பாடு" : "Emergency AI Halt & Override Control"}
              </h3>
              <button className="btn btn-sm" onClick={() => setSosOpen(false)}><X size={13} /></button>
            </div>
            <div className="card-body">
              <p style={{ marginTop: 0, fontSize: 12.4, color: "#43556b" }}>
                Pause automated AI replies immediately on individual threads or halt all active threads at once. Every override is recorded in the hash-chained Audit Log.
              </p>
              {sosMsg && <div className="notice notice-ok">{sosMsg}</div>}
              <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 12 }}>
                <button
                  className="btn btn-danger"
                  onClick={pauseAllActive}
                  disabled={!sosConvs.some((c) => ["ai_auto", "ai_supervised"].includes(c.mode))}
                >
                  <Pause size={14} /> Pause All Active AI Threads
                </button>
              </div>
              <div className="table-wrap" style={{ border: "1px solid #d5deea", borderRadius: 8 }}>
                <table>
                  <thead>
                    <tr>
                      <th>Account</th>
                      <th>Platform</th>
                      <th>Mode</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sosConvs.map((c) => (
                      <tr key={c.id}>
                        <td><strong>{c.counterparty_handle}</strong></td>
                        <td>{c.platform_name}</td>
                        <td><StatusBadge value={c.mode} /></td>
                        <td>
                          {["ai_auto", "ai_supervised"].includes(c.mode) ? (
                            <button className="btn btn-danger btn-sm" onClick={() => pauseThread(c.id)}>
                              <Pause size={12} /> Halt Now
                            </button>
                          ) : (
                            <span style={{ fontSize: 11, color: "#64748b" }}>Inactive</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
