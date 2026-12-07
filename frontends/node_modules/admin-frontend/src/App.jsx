import { useCallback, useEffect, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { AlertTriangle, CheckCircle2, LogOut, PackageCheck, QrCode, RefreshCw, ShieldCheck, Users } from "lucide-react";
import { apiFetch, clearPortalAuth, getPortalAuth, usePortalWebSocket } from "@shared/api";
import HotelFooter from "@shared/HotelFooter";
import HotelOverviewSection from "@shared/HotelOverviewSection";
import PortalAuthCard from "@shared/PortalAuthCard";
import Tilt3DCard from "@shared/Tilt3DCard";

export default function App() {
  const [auth, setAuth] = useState(() => getPortalAuth("admin"));
  const [dashboard, setDashboard] = useState(null);
  const [inventory, setInventory] = useState({ ingredients: [], menu_availability: [] });
  const [activeTab, setActiveTab] = useState("orders");
  const [toast, setToast] = useState("");

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 4000);
  };

  const loadAll = useCallback(async () => {
    if (!auth?.access_token) return;
    try {
      const [dash, inv] = await Promise.all([
        apiFetch("/api/admin/dashboard", { token: auth.access_token }),
        apiFetch("/api/admin/inventory", { token: auth.access_token }),
      ]);
      setDashboard(dash);
      setInventory(inv);
    } catch (err) {
      if (err.message.includes("401")) {
        clearPortalAuth("admin");
        setAuth(null);
      }
    }
  }, [auth?.access_token]);

  useEffect(() => { loadAll(); }, [loadAll]);

  const wsConnected = usePortalWebSocket("admin", (msg) => {
    if (["order_created", "order_updated", "table_updated", "menu_updated"].includes(msg.event)) {
      loadAll();
      if (msg.event === "order_created") showToast(`New Order Received: ${msg.data.order?.order_code} (${msg.data.order?.table_code})`);
    }
  });

  async function toggleIngredientStock(ing) {
    await apiFetch(`/api/admin/inventory/${ing.id}`, {
      method: "PATCH",
      token: auth.access_token,
      body: { is_in_stock: !ing.is_in_stock, stock_quantity: !ing.is_in_stock ? 20 : 0 },
    });
    showToast(`Inventory Synced: '${ing.name}' marked ${!ing.is_in_stock ? "IN STOCK" : "OUT OF STOCK"} across all portals!`);
    loadAll();
  }

  async function restockIngredient(ing, amount) {
    await apiFetch(`/api/admin/inventory/${ing.id}`, {
      method: "PATCH",
      token: auth.access_token,
      body: { stock_quantity: Math.max(0, ing.stock_quantity + amount) },
    });
    loadAll();
  }

  const summary = dashboard?.summary;

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <span className="brand-badge" style={{ background: "linear-gradient(135deg, #1e3a8a, #172554)" }}><ShieldCheck size={18} /></span>
            <div>
              <div style={{ fontSize: "0.96rem", lineHeight: 1.15 }}>
                Admin Portal • Thamizhan Ooru Virundhu <span style={{ color: "var(--primary)", fontSize: "0.84rem" }}>தமிழன் ஊரு விருந்து</span>
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted)" }}>
                Dedicated Admin Frontend (:5177) → Admin Backend (:8004)
              </div>
            </div>
          </div>
          <div className="nav-links">
            <span className="badge badge-green">{wsConnected ? "Live Sync ON" : "Connecting"}</span>
            <a className="nav-pill" href="http://localhost:5174">Waiter App</a>
            <a className="nav-pill" href="http://localhost:5175">Chef App</a>
            <a className="nav-pill" href="http://localhost:5176">Customer App</a>
          </div>
        </div>
      </header>

      <main className="container">
        {toast && <div className="toast-banner">{toast}</div>}

        <HotelOverviewSection compact={true} portalTitle="Admin Portal (:8004)" />

        {!auth ? (
          <PortalAuthCard
            role="admin"
            title="Admin / Manager Restricted Sign-In"
            subtitle="Restricted Admin Access (Max 2 Admins). Centralized view combining waiter orders, pre-orders, table statuses, inventory sync, and customer histories."
            onAuthenticated={setAuth}
          />
        ) : (
          <>
            <div className="card" style={{ marginBottom: "1.2rem", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.85rem", alignItems: "center" }}>
              <div>
                <h2 style={{ margin: 0 }}>Admin &amp; Manager Command Center</h2>
                <div style={{ color: "var(--muted)", fontSize: "0.88rem" }}>
                  Signed in as <strong>{dashboard?.admin?.full_name || auth.user.full_name}</strong> ({auth.user.email})
                </div>
              </div>
              <div style={{ display: "flex", gap: "0.55rem" }}>
                <button type="button" className="btn btn-outline btn-sm" onClick={loadAll}><RefreshCw size={14} /> Refresh</button>
                <button type="button" className="btn btn-outline btn-sm" onClick={() => { clearPortalAuth("admin"); setAuth(null); }}><LogOut size={14} /> Logout</button>
              </div>
            </div>

            {summary && (
              <div className="grid-4" style={{ marginBottom: "1.2rem" }}>
                <Tilt3DCard className="card" maxTilt={6}>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Total Revenue</div>
                  <div style={{ fontSize: "1.6rem", fontWeight: 800, color: "var(--primary)" }}>₹{summary.total_revenue.toFixed(2)}</div>
                  <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{summary.total_orders} total orders</div>
                </Tilt3DCard>
                <Tilt3DCard className="card" maxTilt={6}>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Orders by Source</div>
                  <div style={{ fontSize: "1.05rem", fontWeight: 700, marginTop: 4 }}>Waiter: {summary.waiter_dine_in_orders} • Pre: {summary.scheduled_preorders}</div>
                  <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>QR Self-Orders: {summary.qr_self_orders}</div>
                </Tilt3DCard>
                <Tilt3DCard className="card" maxTilt={6}>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Reservations &amp; Guests</div>
                  <div style={{ fontSize: "1.6rem", fontWeight: 800 }}>{summary.total_reservations}</div>
                  <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{summary.registered_customers} tracked customers</div>
                </Tilt3DCard>
                <Tilt3DCard className="card" maxTilt={6}>
                  <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Kitchen Workload</div>
                  <div style={{ fontSize: "1.45rem", fontWeight: 800, color: "var(--accent)" }}>{summary.kitchen_load.load_level}</div>
                  <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>+{summary.kitchen_load.workload_extra_minutes}m dynamic buffer</div>
                </Tilt3DCard>
              </div>
            )}

            <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem", flexWrap: "wrap" }}>
              {[
                { id: "orders", label: "Unified Live Orders" },
                { id: "reservations", label: "Reservations & Consumption Logs" },
                { id: "staff", label: "Waiter, Chef & Customer Tracking" },
                { id: "inventory", label: "Inventory & Menu Sync" },
                { id: "qr", label: "Table QR Codes (7 Tables)" },
              ].map((t) => (
                <button key={t.id} type="button" className={`btn btn-sm ${activeTab === t.id ? "btn-primary" : "btn-outline"}`} onClick={() => setActiveTab(t.id)}>{t.label}</button>
              ))}
            </div>

            {activeTab === "orders" && dashboard && (
              <div className="card data-table-wrap">
                <h3 style={{ marginTop: 0 }}>Unified Order Tracking</h3>
                <table className="data-table">
                  <thead><tr><th>Code &amp; Type</th><th>Table &amp; Guest</th><th>Items Ordered</th><th>Staff</th><th>Prep &amp; Status</th><th>Total</th></tr></thead>
                  <tbody>
                    {dashboard.orders.map((o) => (
                      <tr key={o.id}>
                        <td><strong>{o.order_code}</strong><div><span className="badge badge-blue">{o.order_type}</span></div></td>
                        <td><strong>{o.table_code}</strong> — {o.customer_name}<div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{o.customer_phone}</div></td>
                        <td>{o.items.map((i) => <div key={i.id}>{i.quantity}× {i.name} (₹{i.line_total.toFixed(0)})</div>)}</td>
                        <td style={{ fontSize: "0.8rem" }}><div>Waiter: {o.waiter_name || "—"}</div><div>Chef: {o.accepted_chef_name || "Pending"}</div></td>
                        <td><span className={`badge ${o.status === "COMPLETED" ? "badge-green" : "badge-amber"}`}>{o.status}</span></td>
                        <td><strong>₹{o.total_amount.toFixed(2)}</strong></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {activeTab === "reservations" && dashboard && (
              <div className="card data-table-wrap">
                <h3 style={{ marginTop: 0 }}>Reservation &amp; Consumption Logs</h3>
                <table className="data-table">
                  <thead><tr><th>Table</th><th>Customer</th><th>Slot</th><th>Type</th><th>Consumption</th><th>Status</th></tr></thead>
                  <tbody>
                    {dashboard.reservations.map((r) => (
                      <tr key={r.id}>
                        <td><strong>{r.table_code}</strong> ({r.party_size}/{r.table_capacity})</td>
                        <td><strong>{r.customer_name}</strong><div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{r.customer_phone}</div></td>
                        <td>{r.booking_date} {r.time_slot}</td>
                        <td><span className="badge badge-blue">{r.booking_type}</span></td>
                        <td>{r.orders.length === 0 ? "Table-only" : r.orders.map((o) => <div key={o.id}>{o.order_code}: {o.items.map((i) => `${i.quantity}× ${i.name}`).join(", ")} (₹{o.total_amount.toFixed(2)})</div>)}</td>
                        <td><span className="badge badge-green">{r.status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {activeTab === "staff" && dashboard && (
              <div className="grid-2">
                <div className="card data-table-wrap">
                  <h3 style={{ marginTop: 0 }}>Waiter &amp; Chef Performance</h3>
                  <table className="data-table">
                    <thead><tr><th>Waiter</th><th>Orders Booked</th></tr></thead>
                    <tbody>{dashboard.waiters.map((w) => <tr key={w.id}><td><strong>{w.full_name}</strong></td><td><strong>{w.orders_booked_count}</strong></td></tr>)}</tbody>
                  </table>
                  <h4 style={{ marginTop: "1rem" }}>Chefs</h4>
                  <table className="data-table">
                    <thead><tr><th>Chef</th><th>Accepted</th><th>Completed</th></tr></thead>
                    <tbody>{dashboard.chefs.map((c) => <tr key={c.id}><td><strong>{c.full_name}</strong></td><td>{c.dishes_accepted_count}</td><td><strong>{c.dishes_completed_count}</strong></td></tr>)}</tbody>
                  </table>
                </div>
                <div className="card data-table-wrap">
                  <h3 style={{ marginTop: 0 }}><Users size={18} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Customer Histories</h3>
                  <table className="data-table">
                    <thead><tr><th>Customer</th><th>Visits</th><th>Points</th><th>Spent</th></tr></thead>
                    <tbody>{dashboard.customers.map((cu) => <tr key={cu.id}><td><strong>{cu.full_name}</strong><div style={{ fontSize: "0.76rem", color: "var(--muted)" }}>{cu.phone}</div></td><td>{cu.visit_count}</td><td>{cu.loyalty_points}</td><td>₹{cu.total_spent.toFixed(2)}</td></tr>)}</tbody>
                  </table>
                </div>
              </div>
            )}

            {activeTab === "inventory" && (
              <div className="grid-2">
                <div className="card">
                  <h3 style={{ marginTop: 0 }}><PackageCheck size={18} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Ingredient Stock (Auto-Syncs Menu)</h3>
                  <div style={{ display: "flex", flexDirection: "column", gap: "0.55rem" }}>
                    {inventory.ingredients.map((ing) => (
                      <div key={ing.id} className="card-soft" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                        <div>
                          <div style={{ fontWeight: 700 }}>{ing.name} <span className={`badge ${ing.is_in_stock && ing.stock_quantity > 0 ? "badge-green" : "badge-red"}`}>{ing.is_in_stock && ing.stock_quantity > 0 ? `${ing.stock_quantity} ${ing.unit}` : "OUT OF STOCK"}</span></div>
                          <div style={{ fontSize: "0.75rem", color: "var(--muted)" }}>Affects {ing.affected_dishes.length} dish(es)</div>
                        </div>
                        <div style={{ display: "flex", gap: 5 }}>
                          <button type="button" className="btn btn-outline btn-sm" onClick={() => restockIngredient(ing, 5)}>+5</button>
                          <button type="button" className={`btn btn-sm ${ing.is_in_stock ? "btn-danger" : "btn-primary"}`} onClick={() => toggleIngredientStock(ing)}>{ing.is_in_stock ? "Mark Out" : "Restock"}</button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="card" style={{ maxHeight: 540, overflowY: "auto" }}>
                  <h3 style={{ marginTop: 0 }}>Synced Menu Availability</h3>
                  <div style={{ display: "flex", flexDirection: "column", gap: "0.45rem" }}>
                    {inventory.menu_availability.map((m) => (
                      <div key={m.id} className="card-soft" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.5rem 0.7rem" }}>
                        <span style={{ fontWeight: 600, fontSize: "0.86rem" }}>{m.name}</span>
                        <span className={`badge ${m.effective_available ? "badge-green" : "badge-red"}`}>
                          {m.effective_available ? <><CheckCircle2 size={12} /> Available</> : <><AlertTriangle size={12} /> Out of Stock</>}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {activeTab === "qr" && dashboard && (
              <div className="card">
                <h3 style={{ marginTop: 0 }}><QrCode size={18} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Table-Side QR Codes (Customer App :5176)</h3>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(210px, 1fr))", gap: "1rem" }}>
                  {dashboard.tables.map((t) => {
                    const url = `http://localhost:5176/table/${t.qr_token}`;
                    return (
                      <Tilt3DCard key={t.id} className="card-soft" style={{ textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
                        <strong>{t.table_code} — {t.label}</strong>
                        <span className="badge badge-gray">Seats {t.capacity} ({t.shape})</span>
                        <div style={{ background: "#fff", padding: 10, borderRadius: 12, border: "1px solid var(--border)" }}><QRCodeSVG value={url} size={128} /></div>
                        <a href={url} className="btn btn-primary btn-sm">Open Guest QR View →</a>
                      </Tilt3DCard>
                    );
                  })}
                </div>
              </div>
            )}
          </>
        )}
      </main>

      <HotelFooter />
    </>
  );
}
