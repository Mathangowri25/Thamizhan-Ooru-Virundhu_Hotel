import { useEffect, useState } from "react";
import { Lock, LogIn, ShieldAlert, UserPlus } from "lucide-react";
import { apiFetch, savePortalAuth } from "../lib/api";

const DEMO_ACCOUNTS = {
  waiter: { identifier: "senthil@thamizhanooru.in", password: "waiter123", label: "Senthil Kumar (Waiter)" },
  chef: { identifier: "arumugam@thamizhanooru.in", password: "chef123", label: "Master Chef Arumugam" },
  customer: { identifier: "9876543210", password: "customer123", label: "Aarav Natarajan (4 Visits • 10% Loyalty)" },
  admin: { identifier: "admin@thamizhanooru.in", password: "admin123", label: "Karthik Sundaram (Admin 1)" },
};

export default function PortalAuthCard({ role, title, subtitle, onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [specialty, setSpecialty] = useState("Multi-Cuisine");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [adminSlots, setAdminSlots] = useState(null);

  useEffect(() => {
    if (role === "admin") {
      apiFetch("/api/auth/admin/slots").then(setAdminSlots).catch(() => {});
    }
  }, [role, mode]);

  const demo = DEMO_ACCOUNTS[role];

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      let data;
      if (mode === "login") {
        data = await apiFetch(`/api/auth/${role}/login`, {
          method: "POST",
          body: { identifier, password },
        });
      } else {
        const body =
          role === "waiter"
            ? { full_name: fullName, email, phone, password }
            : role === "chef"
            ? { full_name: fullName, email, specialty, password }
            : role === "customer"
            ? { full_name: fullName, phone, email: email || null, password }
            : { full_name: fullName, email, password };
        data = await apiFetch(`/api/auth/${role}/signup`, {
          method: "POST",
          body,
        });
      }
      savePortalAuth(role, data);
      onAuthenticated(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function fillDemo() {
    setMode("login");
    setIdentifier(demo.identifier);
    setPassword(demo.password);
  }

  return (
    <div style={{ maxWidth: 480, margin: "2rem auto" }}>
      <div className="card">
        <div style={{ marginBottom: "1rem" }}>
          <span className="badge badge-amber" style={{ marginBottom: "0.5rem" }}>
            <Lock size={13} /> Role-Specific {role.toUpperCase()} Table
          </span>
          <h2 style={{ margin: "0.2rem 0" }}>{title}</h2>
          <p style={{ margin: 0, color: "var(--muted)", fontSize: "0.9rem" }}>{subtitle}</p>
        </div>

        {role === "admin" && adminSlots && (
          <div
            className="card-soft"
            style={{
              marginBottom: "1rem",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              borderColor: adminSlots.signup_allowed ? "var(--border)" : "var(--red)",
            }}
          >
            <span style={{ fontSize: "0.85rem", fontWeight: 600 }}>
              <ShieldAlert size={15} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />
              Restricted Admin Slots: {adminSlots.current_admins} / {adminSlots.max_admins} Used
            </span>
            <span className={`badge ${adminSlots.signup_allowed ? "badge-green" : "badge-red"}`}>
              {adminSlots.signup_allowed ? `${adminSlots.slots_remaining} Slot Open` : "Max 2 Reached"}
            </span>
          </div>
        )}

        <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem" }}>
          <button
            type="button"
            className={`btn btn-sm ${mode === "login" ? "btn-primary" : "btn-outline"}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode("login");
              setError("");
            }}
          >
            <LogIn size={15} /> {role === "customer" ? "Returning Login" : "Login"}
          </button>
          <button
            type="button"
            className={`btn btn-sm ${mode === "signup" ? "btn-primary" : "btn-outline"}`}
            style={{ flex: 1 }}
            disabled={role === "admin" && adminSlots && !adminSlots.signup_allowed}
            onClick={() => {
              setMode("signup");
              setError("");
            }}
          >
            <UserPlus size={15} /> {role === "customer" ? "One-Time Sign-Up" : "Sign-Up"}
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
          {mode === "signup" && (
            <>
              <div>
                <label className="label">Full Name</label>
                <input
                  className="input"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Enter full name"
                />
              </div>

              {(role === "waiter" || role === "customer") && (
                <div>
                  <label className="label">Phone Number</label>
                  <input
                    className="input"
                    required
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="e.g. 9876543210"
                  />
                </div>
              )}

              <div>
                <label className="label">
                  Email {role === "customer" ? "(Optional)" : ""}
                </label>
                <input
                  className="input"
                  type="email"
                  required={role !== "customer"}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@example.com"
                />
              </div>

              {role === "chef" && (
                <div>
                  <label className="label">Kitchen Specialty</label>
                  <input
                    className="input"
                    value={specialty}
                    onChange={(e) => setSpecialty(e.target.value)}
                    placeholder="e.g. Grill & Mains"
                  />
                </div>
              )}
            </>
          )}

          {mode === "login" && (
            <div>
              <label className="label">
                {role === "customer" ? "Phone Number or Email" : "Email Address"}
              </label>
              <input
                className="input"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder={role === "customer" ? "9876543210 or email" : "staff@saffronsage.com"}
              />
            </div>
          )}

          <div>
            <label className="label">Password</label>
            <input
              className="input"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>

          {error && (
            <div className="badge badge-red" style={{ padding: "0.6rem 0.8rem", borderRadius: 10 }}>
              {error}
            </div>
          )}

          <button className="btn btn-primary" type="submit" disabled={loading}>
            {loading
              ? "Please wait..."
              : mode === "login"
              ? `Sign In to ${role.charAt(0).toUpperCase() + role.slice(1)} Portal`
              : "Create Account & Enter"}
          </button>
        </form>

        {demo && (
          <div className="card-soft" style={{ marginTop: "1rem", fontSize: "0.82rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
              <div>
                <div style={{ fontWeight: 700 }}>Demo Credentials</div>
                <div style={{ color: "var(--muted)" }}>{demo.label}</div>
              </div>
              <button type="button" className="btn btn-outline btn-sm" onClick={fillDemo}>
                Auto-Fill
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
