import React, { useEffect, useState } from "react";
import { Database, ShieldCheck, UserPlus } from "lucide-react";
import { apiRequest, AuthUser, humanize } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export function SettingsAdmin({ currentUser }: { currentUser: AuthUser }) {
  const [status, setStatus] = useState<any>(null);
  const [users, setUsers] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [newUser, setNewUser] = useState({
    username: "",
    email: "",
    full_name: "",
    badge_number: "",
    role_name: "analyst",
    password: "",
  });

  const load = async () => {
    try {
      const s = await apiRequest("/api/settings/status");
      setStatus(s);
      if (["admin", "investigator"].includes(currentUser.role)) {
        setUsers(await apiRequest("/api/auth/users"));
      }
    } catch (err: any) {
      setError(err.message);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setInfo("");
    try {
      await apiRequest("/api/auth/users", { method: "POST", body: JSON.stringify(newUser) });
      setNewUser({ username: "", email: "", full_name: "", badge_number: "", role_name: "analyst", password: "" });
      setInfo("User created successfully with PBKDF2-SHA256 salted password hash.");
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const reseedDemo = async () => {
    setError("");
    try {
      const res = await apiRequest("/api/settings/seed-demo", { method: "POST" });
      setInfo(res.already_seeded ? "Controlled demonstration dataset is already loaded." : "Demonstration dataset seeded.");
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div>
      {error && <div className="notice notice-danger">{error}</div>}
      {info && <div className="notice notice-ok">{info}</div>}

      {status && (
        <div className="grid-2">
          <div className="card">
            <div className="card-header">
              <h3 className="card-title"><Database size={15} color="#1B4D89" /> Runtime &amp; AI Configuration</h3>
            </div>
            <div className="card-body" style={{ fontSize: 12.4 }}>
              <p style={{ marginTop: 0 }}><strong>Environment:</strong> {status.environment}</p>
              <p><strong>Database Engine:</strong> {status.database_engine}</p>
              <p><strong>Active AI Engine:</strong> <span className="mono">{status.active_llm_mode}</span></p>
              <p><strong>Base Callback URL:</strong> <span className="mono">{status.base_url}</span></p>
              <hr style={{ border: 0, borderTop: "1px solid #e2e8f0", margin: "12px 0" }} />
              <strong>External Credentials Matrix (Secrets stay backend-only):</strong>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6, marginTop: 8 }}>
                {Object.entries(status.credentials_configured).map(([k, configured]) => (
                  <div key={k} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: 11.5, background: "#f8fafc", padding: "5px 8px", borderRadius: 4, border: "1px solid #e2e8f0" }}>
                    <span>{humanize(k)}</span>
                    <StatusBadge value={configured ? "connected" : "pending_authorization"} label={configured ? "Set" : "Env Unset"} />
                  </div>
                ))}
              </div>
              <div style={{ marginTop: 14 }}>
                <button className="btn btn-sm" onClick={reseedDemo} disabled={!["admin", "investigator"].includes(currentUser.role)}>
                  Ensure Demo Dataset Loaded
                </button>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h3 className="card-title"><ShieldCheck size={15} color="#0F766E" /> Enforced Security &amp; Ethical Guardrails</h3>
            </div>
            <div className="card-body">
              <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12.5, lineHeight: 1.7 }}>
                {status.ethical_guardrails.map((g: string, idx: number) => (
                  <li key={idx}>{g}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}

      {["admin", "investigator"].includes(currentUser.role) && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title"><UserPlus size={15} color="#1B4D89" /> Users &amp; Role-Based Access Control ({users.length})</h3>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Username</th>
                  <th>Full Name</th>
                  <th>Badge</th>
                  <th>Unit</th>
                  <th>Role</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="mono"><strong>{u.username}</strong></td>
                    <td>{u.full_name}</td>
                    <td className="mono">{u.badge_number}</td>
                    <td>{u.unit}</td>
                    <td><span className="badge badge-navy">{u.role}</span></td>
                    <td><StatusBadge value={u.is_active ? "active" : "paused"} label={u.is_active ? "Active" : "Disabled"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {currentUser.role === "admin" && (
            <form onSubmit={createUser} className="card-body" style={{ borderTop: "1px solid #d7dfe9" }}>
              <h4 style={{ margin: "0 0 10px", fontSize: 12.5 }}>Provision New Authorized Account (Admin Only)</h4>
              <div className="grid-3">
                <input className="input" required placeholder="Username" value={newUser.username} onChange={(e) => setNewUser({ ...newUser, username: e.target.value })} />
                <input className="input" required placeholder="Full Name" value={newUser.full_name} onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })} />
                <input className="input" required type="email" placeholder="Email" value={newUser.email} onChange={(e) => setNewUser({ ...newUser, email: e.target.value })} />
                <input className="input" placeholder="Badge # (e.g. SNT-305)" value={newUser.badge_number} onChange={(e) => setNewUser({ ...newUser, badge_number: e.target.value })} />
                <select className="select" value={newUser.role_name} onChange={(e) => setNewUser({ ...newUser, role_name: e.target.value })}>
                  <option value="analyst">Analyst</option>
                  <option value="investigator">Investigator</option>
                  <option value="admin">Admin</option>
                </select>
                <input className="input" required type="password" minLength={8} placeholder="Password (min 8 chars)" value={newUser.password} onChange={(e) => setNewUser({ ...newUser, password: e.target.value })} />
              </div>
              <div style={{ marginTop: 10, display: "flex", justifyContent: "flex-end" }}>
                <button type="submit" className="btn btn-primary btn-sm">Create User</button>
              </div>
            </form>
          )}
        </div>
      )}
    </div>
  );
}
