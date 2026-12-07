import { useCallback, useEffect, useState } from "react";
import { BellRing, CalendarClock, CheckCircle2, ChefHat, Clock, LogOut, RefreshCw, ShieldCheck, Utensils } from "lucide-react";
import { apiFetch, clearPortalAuth, getPortalAuth, usePortalWebSocket } from "@shared/api";
import HotelFooter from "@shared/HotelFooter";
import HotelOverviewSection from "@shared/HotelOverviewSection";
import PortalAuthCard from "@shared/PortalAuthCard";
import Tilt3DCard from "@shared/Tilt3DCard";

export default function App() {
  const [auth, setAuth] = useState(() => getPortalAuth("chef"));
  const [data, setData] = useState({
    chef: null,
    kitchen_load: null,
    waiter_dine_in_queue: [],
    scheduled_preorders_queue: [],
  });
  const [customMinutes, setCustomMinutes] = useState({});
  const [toast, setToast] = useState("");

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 5000);
  };

  const loadQueues = useCallback(async () => {
    if (!auth?.access_token) return;
    try {
      const res = await apiFetch("/api/chef/queues", { token: auth.access_token });
      setData(res);
    } catch (err) {
      if (err.message.includes("401")) {
        clearPortalAuth("chef");
        setAuth(null);
      }
    }
  }, [auth?.access_token]);

  useEffect(() => {
    loadQueues();
  }, [loadQueues]);

  const wsConnected = usePortalWebSocket("chef", (msg) => {
    if (msg.event === "order_created") {
      const o = msg.data.order;
      showToast(`🔔 New ${o.order_type === "SCHEDULED_PREORDER" ? "Scheduled Pre-Order" : "Dine-In Order"}: ${o.order_code} (${o.table_code}) — Est. ${o.estimated_prep_minutes}m`);
      loadQueues();
    } else if (msg.event === "order_updated") {
      loadQueues();
    }
  });

  async function acceptDuration(order) {
    const mins = customMinutes[order.id] ? Number(customMinutes[order.id]) : order.estimated_prep_minutes;
    await apiFetch(`/api/chef/orders/${order.id}/accept`, {
      method: "POST",
      token: auth.access_token,
      body: { accepted_prep_minutes: mins },
    });
    showToast(`Accepted ${order.order_code} with ${mins} min preparation commitment.`);
    loadQueues();
  }

  async function verifyPreOrder(order) {
    await apiFetch(`/api/chef/orders/${order.id}/verify-preorder`, { method: "POST", token: auth.access_token });
    showToast(`Pre-Order ${order.order_code} verified for ${order.scheduled_time_slot}!`);
    loadQueues();
  }

  async function updateStatus(orderId, status) {
    await apiFetch(`/api/chef/orders/${orderId}/status`, { method: "PATCH", token: auth.access_token, body: { status } });
    showToast(`Order marked ${status}.`);
    loadQueues();
  }

  const renderOrderCard = (order, isPreOrder) => (
    <Tilt3DCard key={order.id} className="card-soft" style={{ display: "flex", flexDirection: "column", gap: "0.55rem" }} maxTilt={5}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 6 }}>
        <div>
          <strong style={{ fontSize: "1rem" }}>{order.order_code}</strong> •{" "}
          <span style={{ fontWeight: 700, color: "var(--primary)" }}>{order.table_code}</span>{" "}
          <span className="badge badge-gray">{order.order_type.replace("_", " ")}</span>
        </div>
        <span className={`badge ${order.status === "COMPLETED" || order.status === "READY" ? "badge-green" : order.status === "PENDING" ? "badge-red" : "badge-amber"}`}>
          {order.status}
        </span>
      </div>

      <div style={{ fontSize: "0.84rem", color: "var(--muted)" }}>
        Guest: <strong>{order.customer_name}</strong> ({order.customer_phone})
        {order.waiter_name && ` • Waiter: ${order.waiter_name}`}
        {isPreOrder && (
          <div style={{ marginTop: 3, color: "#92400e", fontWeight: 700 }}>
            <CalendarClock size={14} style={{ verticalAlign: "text-bottom", marginRight: 4 }} />
            Scheduled Arrival: {order.scheduled_date} at {order.scheduled_time_slot}
          </div>
        )}
      </div>

      <div style={{ background: "#fff", border: "1px solid var(--border)", borderRadius: 10, padding: "0.55rem 0.75rem" }}>
        {order.items.map((item) => (
          <div key={item.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "0.86rem", padding: "0.2rem 0", gap: 8 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <img src={item.image_url || "/dishes/hero_virundhu.jpg"} alt={item.name} style={{ width: 34, height: 34, borderRadius: 6, objectFit: "cover" }} />
              <span><strong>{item.quantity}×</strong> {item.name}</span>
            </div>
            <span className="badge badge-gray">{item.item_status}</span>
          </div>
        ))}
        {order.notes && <div style={{ fontSize: "0.78rem", color: "#92400e", marginTop: 4 }}>Note: {order.notes}</div>}
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "0.82rem", flexWrap: "wrap", gap: 6 }}>
        <span><Clock size={13} style={{ verticalAlign: "text-bottom", marginRight: 4 }} />Est. Prep: <strong>{order.estimated_prep_minutes}m</strong>{order.accepted_prep_minutes ? ` • Committed: ${order.accepted_prep_minutes}m` : ""}</span>
        {order.accepted_chef_name && <span style={{ color: "var(--muted)" }}>Accepted by: {order.accepted_chef_name}</span>}
      </div>

      {isPreOrder && (
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <span className={`badge ${order.pre_order_verified ? "badge-green" : "badge-amber"}`}>
            <ShieldCheck size={13} /> {order.pre_order_verified ? "Pre-Order Verified" : "Awaiting Verification"}
          </span>
          {!order.pre_order_verified && (
            <button type="button" className="btn btn-accent btn-sm" onClick={() => verifyPreOrder(order)}>Verify Pre-Order</button>
          )}
        </div>
      )}

      {order.status !== "COMPLETED" && (
        <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap", marginTop: "0.2rem" }}>
          {order.status === "PENDING" && (
            <>
              <input
                type="number"
                min="1"
                max="180"
                className="input"
                style={{ width: 78, padding: "0.35rem 0.5rem", fontSize: "0.82rem" }}
                placeholder={`${order.estimated_prep_minutes}m`}
                value={customMinutes[order.id] ?? ""}
                onChange={(e) => setCustomMinutes((p) => ({ ...p, [order.id]: e.target.value }))}
              />
              <button type="button" className="btn btn-primary btn-sm" onClick={() => acceptDuration(order)}>Accept Duration</button>
            </>
          )}
          {(order.status === "ACCEPTED" || order.status === "PENDING") && (
            <button type="button" className="btn btn-outline btn-sm" onClick={() => updateStatus(order.id, "PREPARING")}>Start Preparing</button>
          )}
          {order.status === "PREPARING" && (
            <button type="button" className="btn btn-accent btn-sm" onClick={() => updateStatus(order.id, "READY")}>Mark Ready</button>
          )}
          <button type="button" className="btn btn-primary btn-sm" onClick={() => updateStatus(order.id, "COMPLETED")}>
            <CheckCircle2 size={14} /> Complete Dish
          </button>
        </div>
      )}
    </Tilt3DCard>
  );

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <span className="brand-badge" style={{ background: "linear-gradient(135deg, #b45309, #78350f)" }}><ChefHat size={18} /></span>
            <div>
              <div style={{ fontSize: "0.96rem", lineHeight: 1.15 }}>
                Chef Kitchen Portal • Thamizhan Ooru Virundhu <span style={{ color: "var(--primary)", fontSize: "0.84rem" }}>தமிழன் ஊரு விருந்து</span>
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted)" }}>
                Dedicated Chef Frontend (:5175) → Chef Backend (:8002)
              </div>
            </div>
          </div>
          <div className="nav-links">
            <span className="badge badge-green">{wsConnected ? "Live Kitchen Sync ON" : "Connecting"}</span>
            <a className="nav-pill" href="http://localhost:5174">Waiter App</a>
            <a className="nav-pill" href="http://localhost:5176">Customer App</a>
            <a className="nav-pill" href="http://localhost:5177">Admin App</a>
          </div>
        </div>
      </header>

      <main className="container">
        {toast && <div className="toast-banner"><BellRing size={15} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />{toast}</div>}

        <HotelOverviewSection compact={true} portalTitle="Chef Kitchen Portal (:8002)" />

        {!auth ? (
          <PortalAuthCard
            role="chef"
            title="Chef (Kitchen) Portal Sign-In"
            subtitle="Individual Chef Login & Sign-Up logging which chef accepted and completed each dine-in or pre-ordered dish."
            onAuthenticated={setAuth}
          />
        ) : (
          <>
            <div className="card" style={{ marginBottom: "1.2rem", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.85rem", alignItems: "center" }}>
              <div>
                <h2 style={{ margin: 0 }}>Chef Kitchen Display System</h2>
                <div style={{ color: "var(--muted)", fontSize: "0.88rem" }}>
                  <strong>{data.chef?.full_name || auth.user.full_name}</strong> ({data.chef?.specialty || auth.user.specialty}) • Accepted:{" "}
                  <strong>{data.chef?.dishes_accepted_count ?? 0}</strong> • Completed:{" "}
                  <strong style={{ color: "var(--primary)" }}>{data.chef?.dishes_completed_count ?? 0}</strong>
                </div>
              </div>
              <div style={{ display: "flex", gap: "0.55rem", alignItems: "center" }}>
                {data.kitchen_load && <span className="badge badge-amber">Workload: {data.kitchen_load.load_level} ({data.kitchen_load.active_orders_count} active)</span>}
                <button type="button" className="btn btn-outline btn-sm" onClick={loadQueues}><RefreshCw size={14} /> Refresh</button>
                <button type="button" className="btn btn-outline btn-sm" onClick={() => { clearPortalAuth("chef"); setAuth(null); }}><LogOut size={14} /> Logout</button>
              </div>
            </div>

            <div className="chef-columns">
              <div className="queue-column">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.85rem" }}>
                  <h3 style={{ margin: 0 }}><Utensils size={18} style={{ verticalAlign: "text-bottom", marginRight: 6, color: "var(--primary)" }} />Waiter Dine-In &amp; QR Orders</h3>
                  <span className="badge badge-blue">{data.waiter_dine_in_queue.length} Total</span>
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                  {data.waiter_dine_in_queue.length === 0 ? <p style={{ color: "var(--muted)" }}>No immediate dine-in orders in queue.</p> : data.waiter_dine_in_queue.map((o) => renderOrderCard(o, false))}
                </div>
              </div>

              <div className="queue-column">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.85rem" }}>
                  <h3 style={{ margin: 0 }}><CalendarClock size={18} style={{ verticalAlign: "text-bottom", marginRight: 6, color: "var(--accent)" }} />Scheduled Pre-Orders</h3>
                  <span className="badge badge-amber">{data.scheduled_preorders_queue.length} Total</span>
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                  {data.scheduled_preorders_queue.length === 0 ? <p style={{ color: "var(--muted)" }}>No scheduled advance pre-orders yet.</p> : data.scheduled_preorders_queue.map((o) => renderOrderCard(o, true))}
                </div>
              </div>
            </div>
          </>
        )}
      </main>

      <HotelFooter />
    </>
  );
}
