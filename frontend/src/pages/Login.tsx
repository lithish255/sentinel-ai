import React, { useState } from "react";
import { Lock, ShieldCheck } from "lucide-react";
import { apiRequest, setAuth, AuthUser } from "../api";
import { BrandMark } from "../components/BrandMark";

export function Login({ onLogin }: { onLogin: (user: AuthUser) => void }) {
  const [username, setUsername] = useState("investigator");
  const [password, setPassword] = useState("Investigate@2026");
  const [lang, setLang] = useState<"en" | "ta">("en");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await apiRequest("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setAuth(res.access_token, res.user);
      onLogin(res.user);
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-shell">
      <div className="kavalan-stripe" />
      <header className="login-header-banner">
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <BrandMark size={42} />
          <div>
            <div style={{ fontSize: 18, fontWeight: 800, letterSpacing: "0.05em" }}>SENTINEL AI</div>
            <div style={{ fontSize: 11.2, color: "#b7cde9" }}>
              {lang === "ta"
                ? "இணையவழி குற்ற விசாரணை & உதவி தளம்"
                : "Cybercrime Investigation & Rapid Response Console"}
            </div>
          </div>
        </div>
        <div className="lang-toggle">
          <button type="button" className={lang === "en" ? "active" : ""} onClick={() => setLang("en")}>EN</button>
          <button type="button" className={lang === "ta" ? "active" : ""} onClick={() => setLang("ta")}>தமிழ்</button>
        </div>
      </header>

      <div className="login-grid">
        <section className="login-info-panel">
          <span className="badge badge-navy">
            {lang === "ta" ? "அங்கீகரிக்கப்பட்ட விசாரணை தளம்" : "Authorized Investigation Console"}
          </span>
          <h1>
            {lang === "ta"
              ? "ஏஜென்டிக் AI இணையவழி குற்ற அடையாளம் & கண்காணிப்பு அமைப்பு"
              : "Agentic AI-Powered Interactive Honeypot & Profiling System"}
          </h1>
          <p>
            {lang === "ta"
              ? "தமிழ்நாடு காவல் பயன்பாடுகளின் (காவலன் / காவல் உதவி) எளிமை மற்றும் உடனடி அணுகல் வடிவமைப்பால் ஈர்க்கப்பட்ட சுயாதீன விசாரணை தளம்."
              : "Inspired by the clarity, one-tap accessibility, and rapid-response layout of Tamil Nadu citizen-safety applications. No official government seals or logos are copied."}
          </p>

          <div className="login-pillars">
            <div className="login-pillar red">
              <strong>{lang === "ta" ? "உடனடி AI நிறுத்தம் (SOS)" : "One-Tap Emergency Halt"}</strong>
              <span>Pause or take over any active AI thread instantly with full human control.</span>
            </div>
            <div className="login-pillar green">
              <strong>{lang === "ta" ? "SHA-256 ஆதாரப் பாதுகாப்பு" : "Verified Evidence Integrity"}</strong>
              <span>Original messages locked separately from AI summaries with SHA-256 hashing.</span>
            </div>
            <div className="login-pillar">
              <strong>{lang === "ta" ? "பல்வேறு தள இணைப்பு" : "Cross-Platform Correlation"}</strong>
              <span>Exact matches, weak similarities, and conflicts displayed separately for review.</span>
            </div>
            <div className="login-pillar gold">
              <strong>{lang === "ta" ? "நெறிமுறை பாதுகாப்புகள்" : "Ethical Guardrails"}</strong>
              <span>Authorized test accounts only. Zero OTP collection, bypassing, or payments.</span>
            </div>
          </div>
        </section>

        <section className="login-card">
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 14 }}>
            <div style={{ background: "#fdebed", padding: 9, borderRadius: 999 }}>
              <ShieldCheck size={20} color="#c81e2b" />
            </div>
            <div>
              <h2>{lang === "ta" ? "விசாரணை அதிகாரி உள்நுழைவு" : "Investigator Sign In"}</h2>
              <div style={{ fontSize: 11.8, color: "#64748b" }}>
                {lang === "ta" ? "பாதுகாப்பான பங்கு-அடிப்படை அணுகல் (RBAC)" : "Secure role-based access control (RBAC)"}
              </div>
            </div>
          </div>

          {error && <div className="notice notice-danger">{error}</div>}

          <form onSubmit={submit}>
            <div className="field">
              <label htmlFor="login-username">{lang === "ta" ? "பயனர் பெயர்" : "Username"}</label>
              <input
                id="login-username"
                className="input"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                autoFocus
              />
            </div>
            <div className="field">
              <label htmlFor="login-password">{lang === "ta" ? "கடவுச்சொல்" : "Password"}</label>
              <input
                id="login-password"
                type="password"
                className="input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <button type="submit" className="btn btn-navy" style={{ width: "100%", padding: "10px 14px", marginTop: 4 }} disabled={loading}>
              <Lock size={14} /> {loading ? "Authenticating…" : lang === "ta" ? "உள்நுழைக" : "Sign In to Sentinel AI"}
            </button>
          </form>

          <div className="demo-creds-box">
            <strong>{lang === "ta" ? "மதிப்பீட்டு கணக்குகள்:" : "Authorized Demo Accounts:"}</strong>
            <div>
              <button
                type="button"
                className="demo-cred-btn"
                onClick={() => { setUsername("investigator"); setPassword("Investigate@2026"); }}
              >
                Investigator
              </button>
              <button
                type="button"
                className="demo-cred-btn"
                onClick={() => { setUsername("admin"); setPassword("Sentinel@2026"); }}
              >
                Admin
              </button>
              <button
                type="button"
                className="demo-cred-btn"
                onClick={() => { setUsername("analyst"); setPassword("Analyze@2026"); }}
              >
                Analyst
              </button>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
