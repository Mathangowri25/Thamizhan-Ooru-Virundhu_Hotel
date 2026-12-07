import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { QRCodeSVG } from "qrcode.react";
import { AlertTriangle, CheckCircle2, LogOut, PackageCheck, QrCode, RefreshCw, ShieldCheck, Users } from "lucide-react";
import HotelOverviewSection from "../components/HotelOverviewSection";
import PortalAuthCard from "../components/PortalAuthCard";
import { apiFetch, clearPortalAuth, getPortalAuth, usePortalWebSocket } from "../lib/api";

export default function AdminPortal() {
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

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const wsConnected = usePortalWebSocket("admin", (msg) => {
    if (["order_created", "order_updated", "table_updated", "menu_updated"].includes(msg.event)) {
      loadAll();
      if (msg.event === "order_created") {
        showToast(`New Order Received: ${msg.data.order?.order_code} (${msg.data.order?.table_code})`);
      }
    }
  });

  if (!auth) {
    return (
      <div className="container">
        <HotelOverviewSection compact={true} portalTitle="Admin Portal" />
        <PortalAuthCard
          role="admin"
          title="Admin / Manager Restricted Sign-In"
          subtitle="Restricted Admin Access (Max 2 Admins). Centralized view combining waiter orders, pre-orders, table statuses, inventory sync, and customer histories."
          onAuthenticated={setAuth}
        />
      </div>
    );
  }

  async function toggleIngredientStock(ing) {
    await apiFetch(`/api/admin/inventory/${ing.id}`, {
      method: "PATCH",
      token: auth.access_token,
      body: {
        is_in_stock: !ing.is_in_stock,
        stock_quantity: !ing.is_in_stock ? 20 : 0,
      },
    });
    showToast(
      `Inventory Synced: '${ing.name}' marked ${!ing.is_in_stock ? "IN STOCK" : "OUT OF STOCK"} across all portals!`
    );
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
    <div className="container">
      {toast && <div className="toast-banner">{toast}</div>}

      <HotelOverviewSection compact={true} portalTitle="Admin Portal" />

      <div className="card" style={{ marginBottom: "1.25rem", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "1rem", alignItems: "center" }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <ShieldCheck size={22} color="var(--primary)" />
            <h2 style={{ margin: 0 }}>Admin &amp; Manager Command Center</h2>
            <span className="badge badge-green">{wsConnected ? "Live Sync ON" : "Connecting..."}</span>
          </div>
          <div style={{ color: "var(--muted)", fontSize: "0.88rem" }}>
            Signed in as <strong>{dashboard?.admin?.full_name || auth.user.full_name}</strong> ({auth.user.email})
          </div>
        </div>
        <div style={{ display: "flex", gap: "0.6rem" }}>
          <button type="button" className="btn btn-outline btn-sm" onClick={loadAll}>
            <RefreshCw size={14} /> Refresh
          </button>
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={() => {
              clearPortalAuth("admin");
              setAuth(null);
            }}
          >
            <LogOut size={14} /> Logout
          </button>
        </div>
      </div>

      {/* KPI Summary Cards */}
      {summary && (
        <div className="grid-4" style={{ marginBottom: "1.25rem" }}>
          <div className="card">
            <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Total Revenue</div>
            <div style={{ fontSize: "1.65rem", fontWeight: 800, color: "var(--primary)" }}>
              ₹{summary.total_revenue.toFixed(2)}
            </div>
            <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{summary.total_orders} total orders</div>
          </div>
          <div className="card">
            <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Orders by Source</div>
            <div style={{ fontSize: "1.1rem", fontWeight: 700, marginTop: 4 }}>
              Waiter: {summary.waiter_dine_in_orders} • Pre-Order: {summary.scheduled_preorders}
            </div>
            <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>QR Self-Orders: {summary.qr_self_orders}</div>
          </div>
          <div className="card">
            <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Reservations &amp; Guests</div>
            <div style={{ fontSize: "1.65rem", fontWeight: 800 }}>{summary.total_reservations}</div>
            <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
              {summary.registered_customers} tracked customers
            </div>
          </div>
          <div className="card">
            <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Kitchen Workload</div>
            <div style={{ fontSize: "1.45rem", fontWeight: 800, color: "var(--accent)" }}>
              {summary.kitchen_load.load_level}
            </div>
            <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
              +{summary.kitchen_load.workload_extra_minutes}m dynamic buffer
            </div>
          </div>
        </div>
      )}

      {/* Navigation Tabs */}
      <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        {[
          { id: "orders", label: "Unified Live Orders" },
          { id: "reservations", label: "Reservations & Consumption Logs" },
          { id: "staff", label: "Waiter, Chef & Customer Tracking" },
          { id: "inventory", label: "Inventory & Menu Sync" },
          { id: "qr", label: "Table QR Codes (7 Tables)" },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            className={`btn btn-sm ${activeTab === t.id ? "btn-primary" : "btn-outline"}`}
            onClick={() => setActiveTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab 1: Unified Orders */}
      {activeTab === "orders" && dashboard && (
        <div className="card data-table-wrap">
          <h3 style={{ marginTop: 0 }}>Unified Order Tracking (Waiter Dine-In + Pre-Orders + QR Self-Orders)</h3>
          <table className="data-table">
            <thead>
              <tr>
                <th>Code &amp; Type</th>
                <th>Table &amp; Guest</th>
                <th>Items Ordered</th>
                <th>Staff Accountability</th>
                <th>Prep &amp; Status</th>
                <th>Total</th>
              </tr>
            </thead>
            <tbody>
              {dashboard.orders.map((o) => (
                <tr key={o.id}>
                  <td>
                    <strong>{o.order_code}</strong>
                    <div>
                      <span className="badge badge-blue">{o.order_type}</span>
                    </div>
                  </td>
                  <td>
                    <strong>{o.table_code}</strong> — {o.customer_name}
                    <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{o.customer_phone}</div>
                    {o.scheduled_time_slot && (
                      <div style={{ fontSize: "0.78rem", color: "#92400e" }}>
                        Slot: {o.scheduled_date} {o.scheduled_time_slot}
                      </div>
                    )}
                  </td>
                  <td>
                    {o.items.map((i) => (
                      <div key={i.id}>
                        {i.quantity}× {i.name} (₹{i.line_total.toFixed(2)})
                      </div>
                    ))}
                  </td>
                  <td style={{ fontSize: "0.82rem" }}>
                    <div>Waiter: {o.waiter_name || "—"}</div>
                    <div>Accepted: {o.accepted_chef_name || "Pending"}</div>
                    <div>Completed: {o.completed_chef_name || "—"}</div>
                  </td>
                  <td>
                    <span className={`badge ${o.status === "COMPLETED" ? "badge-green" : "badge-amber"}`}>
                      {o.status}
                    </span>
                    <div style={{ fontSize: "0.78rem", color: "var(--muted)", marginTop: 3 }}>
                      Est {o.estimated_prep_minutes}m
                      {o.accepted_prep_minutes ? ` / Acc ${o.accepted_prep_minutes}m` : ""}
                    </div>
                  </td>
                  <td>
                    <strong>₹{o.total_amount.toFixed(2)}</strong>
                    {o.discount_amount > 0 && (
                      <div style={{ fontSize: "0.75rem", color: "var(--green)" }}>
                        -₹{o.discount_amount.toFixed(2)} Loyalty
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Tab 2: Reservations & Consumption Logs */}
      {activeTab === "reservations" && dashboard && (
        <div className="card data-table-wrap">
          <h3 style={{ marginTop: 0 }}>Reservation &amp; Consumption Logs</h3>
          <table className="data-table">
            <thead>
              <tr>
                <th>Table</th>
                <th>Customer &amp; Visits</th>
                <th>Arrival Date &amp; Slot</th>
                <th>Booking Type &amp; Channel</th>
                <th>Itemized Consumption</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {dashboard.reservations.map((r) => (
                <tr key={r.id}>
                  <td>
                    <strong>{r.table_code}</strong> ({r.party_size}/{r.table_capacity} seats)
                  </td>
                  <td>
                    <strong>{r.customer_name}</strong>
                    <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                      {r.customer_phone} • {r.customer_visit_count} visits
                    </div>
                  </td>
                  <td>
                    {r.booking_date} at <strong>{r.time_slot}</strong>
                  </td>
                  <td>
                    <span className="badge badge-blue">{r.booking_type}</span>
                    <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>Via {r.booked_via}</div>
                  </td>
                  <td>
                    {r.orders.length === 0 ? (
                      <span style={{ color: "var(--muted)" }}>Table-only reservation</span>
                    ) : (
                      r.orders.map((o) => (
                        <div key={o.id} style={{ fontSize: "0.82rem" }}>
                          <strong>{o.order_code}:</strong>{" "}
                          {o.items.map((i) => `${i.quantity}× ${i.name}`).join(", ")} (₹{o.total_amount.toFixed(2)})
                        </div>
                      ))
                    )}
                  </td>
                  <td>
                    <span className={`badge ${r.status === "CONFIRMED" ? "badge-green" : "badge-gray"}`}>
                      {r.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Tab 3: Waiter, Chef & Customer Performance */}
      {activeTab === "staff" && dashboard && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Waiter Performance (`waiters` Table)</h3>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Waiter</th>
                  <th>Orders Booked Count</th>
                </tr>
              </thead>
              <tbody>
                {dashboard.waiters.map((w) => (
                  <tr key={w.id}>
                    <td>
                      <strong>{w.full_name}</strong>
                      <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{w.email}</div>
                    </td>
                    <td>
                      <strong style={{ fontSize: "1.1rem", color: "var(--primary)" }}>
                        {w.orders_booked_count}
                      </strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            <h3 style={{ marginTop: "1.5rem" }}>Chef Productivity (`chefs` Table)</h3>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Chef</th>
                  <th>Accepted</th>
                  <th>Completed</th>
                </tr>
              </thead>
              <tbody>
                {dashboard.chefs.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <strong>{c.full_name}</strong>
                      <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{c.specialty}</div>
                    </td>
                    <td>{c.dishes_accepted_count}</td>
                    <td>
                      <strong style={{ color: "var(--primary)" }}>{c.dishes_completed_count}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>
              <Users size={18} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />
              Customer Dining Histories (`customers` Table)
            </h3>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Customer</th>
                  <th>Visits</th>
                  <th>Points</th>
                  <th>Total Spent</th>
                </tr>
              </thead>
              <tbody>
                {dashboard.customers.map((cu) => (
                  <tr key={cu.id}>
                    <td>
                      <strong>{cu.full_name}</strong>
                      <div style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{cu.phone}</div>
                    </td>
                    <td>{cu.visit_count}</td>
                    <td>{cu.loyalty_points}</td>
                    <td>₹{cu.total_spent.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tab 4: Automated Inventory & Menu Sync */}
      {activeTab === "inventory" && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginTop: 0 }}>
              <PackageCheck size={18} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />
              Kitchen Ingredient Stock (Auto-Syncs Menu)
            </h3>
            <p style={{ fontSize: "0.85rem", color: "var(--muted)", marginTop: 0 }}>
              Toggling an ingredient Out of Stock immediately marks affected dishes as Unavailable across Waiter, Pre-Order, QR Self-Ordering, and AI Chatbot interfaces via WebSockets.
            </p>
            <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
              {inventory.ingredients.map((ing) => (
                <div key={ing.id} className="card-soft" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
                  <div>
                    <div style={{ fontWeight: 700 }}>
                      {ing.name}{" "}
                      <span className={`badge ${ing.is_in_stock && ing.stock_quantity > 0 ? "badge-green" : "badge-red"}`}>
                        {ing.is_in_stock && ing.stock_quantity > 0 ? `${ing.stock_quantity} ${ing.unit}` : "OUT OF STOCK"}
                      </span>
                    </div>
                    <div style={{ fontSize: "0.76rem", color: "var(--muted)" }}>
                      Affects: {ing.affected_dishes.join(", ") || "None"}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: 6 }}>
                    <button type="button" className="btn btn-outline btn-sm" onClick={() => restockIngredient(ing, 5)}>
                      +5
                    </button>
                    <button
                      type="button"
                      className={`btn btn-sm ${ing.is_in_stock ? "btn-danger" : "btn-primary"}`}
                      onClick={() => toggleIngredientStock(ing)}
                    >
                      {ing.is_in_stock ? "Mark Out" : "Restock"}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Live Synced Menu Status</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              {inventory.menu_availability.map((m) => (
                <div key={m.id} className="card-soft" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div>
                    <div style={{ fontWeight: 700 }}>{m.name}</div>
                    {m.reason && <div style={{ fontSize: "0.76rem", color: "#991b1b" }}>{m.reason}</div>}
                  </div>
                  <span className={`badge ${m.effective_available ? "badge-green" : "badge-red"}`}>
                    {m.effective_available ? (
                      <>
                        <CheckCircle2 size={12} /> Available
                      </>
                    ) : (
                      <>
                        <AlertTriangle size={12} /> Unavailable
                      </>
                    )}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Tab 5: Printable Table QR Codes */}
      {activeTab === "qr" && dashboard && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>
            <QrCode size={18} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />
            Table-Side QR Code Self-Ordering (All 7 Tables)
          </h3>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: "1rem" }}>
            {dashboard.tables.map((t) => {
              const url = `${window.location.origin}/table/${t.qr_token}`;
              return (
                <div key={t.id} className="card-soft" style={{ textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
                  <strong>{t.table_code} — {t.label}</strong>
                  <span className="badge badge-gray">Seats {t.capacity} ({t.shape})</span>
                  <div style={{ background: "#fff", padding: 10, borderRadius: 12, border: "1px solid var(--border)" }}>
                    <QRCodeSVG value={url} size={132} />
                  </div>
                  <Link to={`/table/${t.qr_token}`} className="btn btn-primary btn-sm">
                    Open Guest QR View →
                  </Link>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
