import { useCallback, useEffect, useState } from "react";
import { Clock, LogOut, RefreshCw, Send, ShoppingBag, Sparkles, Trash2, UserCheck } from "lucide-react";
import { apiFetch, clearPortalAuth, getPortalAuth, usePortalWebSocket } from "@shared/api";
import HotelFooter from "@shared/HotelFooter";
import HotelOverviewSection from "@shared/HotelOverviewSection";
import MenuCatalogBrowser from "@shared/MenuCatalogBrowser";
import PortalAuthCard from "@shared/PortalAuthCard";

export default function App() {
  const [auth, setAuth] = useState(() => getPortalAuth("waiter"));
  const [menu, setMenu] = useState([]);
  const [categories, setCategories] = useState([]);
  const [kitchenLoad, setKitchenLoad] = useState(null);
  const [tables, setTables] = useState([]);
  const [ordersData, setOrdersData] = useState({ waiter: null, my_orders: [], floor_orders: [] });

  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("");
  const [loyaltyPreview, setLoyaltyPreview] = useState(null);
  const [tableId, setTableId] = useState("");
  const [notes, setNotes] = useState("");
  const [cart, setCart] = useState([]);
  const [estimate, setEstimate] = useState(null);
  const [toast, setToast] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 4000);
  };

  const loadAll = useCallback(async () => {
    if (!auth?.access_token) return;
    try {
      const [menuRes, tablesRes, waiterRes] = await Promise.all([
        apiFetch("/api/restaurant/menu"),
        apiFetch("/api/restaurant/tables"),
        apiFetch("/api/waiter/orders", { token: auth.access_token }),
      ]);
      setMenu(menuRes.items || []);
      setCategories(menuRes.categories || []);
      setKitchenLoad(menuRes.kitchen_load);
      setTables(tablesRes.tables || []);
      if (!tableId && tablesRes.tables?.length) {
        setTableId(String(tablesRes.tables[0].id));
      }
      setOrdersData(waiterRes);
    } catch (err) {
      if (err.message.includes("401") || err.message.includes("token")) {
        clearPortalAuth("waiter");
        setAuth(null);
      }
    }
  }, [auth?.access_token, tableId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const wsConnected = usePortalWebSocket("waiter", (msg) => {
    if (["order_created", "order_updated", "menu_updated", "table_updated"].includes(msg.event)) {
      loadAll();
      if (msg.event === "menu_updated") showToast("Live Inventory Sync: Menu availability updated!");
      else if (msg.event === "order_updated") showToast(`Kitchen Update: ${msg.data.order?.order_code} → ${msg.data.order?.status}`);
    }
  });

  useEffect(() => {
    if (!auth?.access_token || customerPhone.trim().length < 6) {
      setLoyaltyPreview(null);
      return;
    }
    const timer = setTimeout(() => {
      apiFetch(`/api/waiter/customer-lookup?phone=${encodeURIComponent(customerPhone.trim())}`, { token: auth.access_token })
        .then((res) => {
          if (res.found) {
            setLoyaltyPreview(res.customer);
            if (!customerName.trim()) setCustomerName(res.customer.full_name);
          } else setLoyaltyPreview(null);
        })
        .catch(() => {});
    }, 350);
    return () => clearTimeout(timer);
  }, [customerPhone, auth?.access_token]);

  useEffect(() => {
    if (cart.length === 0) {
      setEstimate(null);
      return;
    }
    apiFetch(`/api/restaurant/estimate-order?customer_phone=${encodeURIComponent(customerPhone)}`, {
      method: "POST",
      body: cart.map((c) => ({ menu_item_id: c.menu_item.id, quantity: c.quantity })),
    })
      .then(setEstimate)
      .catch(() => {});
  }, [cart, customerPhone]);

  function addToCart(item) {
    if (!item.is_available) return;
    setCart((prev) => {
      const existing = prev.find((c) => c.menu_item.id === item.id);
      if (existing) return prev.map((c) => (c.menu_item.id === item.id ? { ...c, quantity: c.quantity + 1 } : c));
      return [...prev, { menu_item: item, quantity: 1 }];
    });
  }

  function updateQty(menuId, delta) {
    setCart((prev) => prev.map((c) => (c.menu_item.id === menuId ? { ...c, quantity: c.quantity + delta } : c)).filter((c) => c.quantity > 0));
  }

  async function confirmDispatchOrder(e) {
    e.preventDefault();
    if (!customerName.trim() || !customerPhone.trim() || !tableId || cart.length === 0) {
      showToast("Please enter customer name, phone, table, and at least one dish.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiFetch("/api/waiter/orders", {
        method: "POST",
        token: auth.access_token,
        body: {
          customer_name: customerName.trim(),
          customer_phone: customerPhone.trim(),
          table_id: Number(tableId),
          items: cart.map((c) => ({ menu_item_id: c.menu_item.id, quantity: c.quantity })),
          notes: notes.trim(),
        },
      });
      showToast(`Order ${res.order.order_code} dispatched to Chef & Admin! (Booked count: ${res.waiter_orders_booked_count})`);
      setCart([]);
      setCustomerName("");
      setCustomerPhone("");
      setNotes("");
      setLoyaltyPreview(null);
      loadAll();
    } catch (err) {
      showToast(`Error: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <span className="brand-badge"><UserCheck size={18} /></span>
            <div>
              <div style={{ fontSize: "0.96rem", lineHeight: 1.15 }}>
                Waiter Portal • Thamizhan Ooru Virundhu <span style={{ color: "var(--primary)", fontSize: "0.84rem" }}>தமிழன் ஊரு விருந்து</span>
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted)" }}>
                Dedicated Waiter Frontend (:5174) → Waiter Backend (:8001)
              </div>
            </div>
          </div>
          <div className="nav-links">
            <span className="badge badge-green">{wsConnected ? "Live Sync ON" : "Connecting"}</span>
            <a className="nav-pill" href="http://localhost:5176">Customer App</a>
            <a className="nav-pill" href="http://localhost:5175">Chef App</a>
            <a className="nav-pill" href="http://localhost:5177">Admin App</a>
          </div>
        </div>
      </header>

      <main className="container">
        {toast && <div className="toast-banner">{toast}</div>}

        <HotelOverviewSection compact={true} portalTitle="Waiter Portal (:8001)" />

        {!auth ? (
          <PortalAuthCard
            role="waiter"
            title="Waiter Portal Sign-In"
            subtitle="Individual Waiter Login & Sign-Up backed by the Waiters database table for order-count performance tracking."
            onAuthenticated={setAuth}
          />
        ) : (
          <>
            <div className="card" style={{ marginBottom: "1.2rem", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.85rem", alignItems: "center" }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                  <h2 style={{ margin: 0 }}>Waiter Ordering Desk</h2>
                  {kitchenLoad && (
                    <span className="badge badge-amber">
                      <Clock size={12} /> Kitchen Load: {kitchenLoad.load_level} (+{kitchenLoad.workload_extra_minutes}m)
                    </span>
                  )}
                </div>
                <div style={{ color: "var(--muted)", fontSize: "0.88rem" }}>
                  Waiter: <strong>{ordersData.waiter?.full_name || auth.user.full_name}</strong> • Total Orders Booked:{" "}
                  <strong style={{ color: "var(--primary)", fontSize: "1rem" }}>
                    {ordersData.waiter?.orders_booked_count ?? auth.user.orders_booked_count}
                  </strong>
                </div>
              </div>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button type="button" className="btn btn-outline btn-sm" onClick={loadAll}><RefreshCw size={14} /> Refresh</button>
                <button type="button" className="btn btn-outline btn-sm" onClick={() => { clearPortalAuth("waiter"); setAuth(null); }}><LogOut size={14} /> Logout</button>
              </div>
            </div>

            <div className="split-layout">
              <div className="card">
                <h3 style={{ marginTop: 0 }}>Hotel Menu with Real Dish Photos ({menu.length} Dishes)</h3>
                <MenuCatalogBrowser items={menu} categories={categories} onSelectDish={addToCart} actionLabel="Add to Table Order" compactImage={true} />
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: "1.15rem" }}>
                <form className="card" onSubmit={confirmDispatchOrder}>
                  <h3 style={{ marginTop: 0 }}>
                    <ShoppingBag size={18} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />
                    Customer Capture &amp; Order Dispatch
                  </h3>

                  <div style={{ display: "flex", flexDirection: "column", gap: "0.7rem" }}>
                    <div>
                      <label className="label">Customer Phone Number</label>
                      <input className="input" required value={customerPhone} onChange={(e) => setCustomerPhone(e.target.value)} placeholder="Enter phone (e.g. 9876543210)" />
                    </div>
                    {loyaltyPreview && (
                      <div className="badge badge-green" style={{ padding: "0.48rem 0.7rem", borderRadius: 10 }}>
                        <Sparkles size={14} /> Returning Guest ({loyaltyPreview.visit_count} visits) — {loyaltyPreview.offer_label || loyaltyPreview.loyalty_tier}
                      </div>
                    )}
                    <div>
                      <label className="label">Customer Name</label>
                      <input className="input" required value={customerName} onChange={(e) => setCustomerName(e.target.value)} placeholder="Guest full name" />
                    </div>
                    <div>
                      <label className="label">Table Number</label>
                      <select className="select" value={tableId} onChange={(e) => setTableId(e.target.value)}>
                        {tables.map((t) => (
                          <option key={t.id} value={t.id}>{t.table_code} — {t.label} (Seats {t.capacity})</option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="label">Kitchen Notes (Optional)</label>
                      <input className="input" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Less spicy, extra curry leaves..." />
                    </div>
                  </div>

                  <hr style={{ border: "none", borderTop: "1px solid var(--border)", margin: "0.9rem 0" }} />

                  <div style={{ fontWeight: 700, marginBottom: "0.45rem" }}>Selected Items ({cart.length})</div>
                  {cart.length === 0 ? (
                    <p style={{ color: "var(--muted)", fontSize: "0.85rem" }}>Tap dishes from the menu to schedule the order.</p>
                  ) : (
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.45rem", marginBottom: "0.85rem" }}>
                      {cart.map((c) => (
                        <div key={c.menu_item.id} className="card-soft" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.5rem 0.7rem" }}>
                          <div>
                            <div style={{ fontWeight: 600, fontSize: "0.86rem" }}>{c.menu_item.emoji} {c.menu_item.name}</div>
                            <div style={{ fontSize: "0.76rem", color: "var(--muted)" }}>₹{c.menu_item.price.toFixed(0)} each</div>
                          </div>
                          <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                            <button type="button" className="btn btn-outline btn-sm" onClick={() => updateQty(c.menu_item.id, -1)}>-</button>
                            <strong>{c.quantity}</strong>
                            <button type="button" className="btn btn-outline btn-sm" onClick={() => updateQty(c.menu_item.id, 1)}>+</button>
                            <button type="button" className="btn btn-outline btn-sm" onClick={() => updateQty(c.menu_item.id, -c.quantity)}><Trash2 size={13} /></button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {estimate && (
                    <div className="card-soft" style={{ marginBottom: "0.85rem", fontSize: "0.86rem" }}>
                      <div style={{ display: "flex", justifyContent: "space-between" }}><span>Estimated Prep Duration:</span><strong>~{estimate.estimated_prep_minutes} mins</strong></div>
                      <div style={{ display: "flex", justifyContent: "space-between" }}><span>Subtotal:</span><span>₹{estimate.subtotal_amount.toFixed(2)}</span></div>
                      {estimate.loyalty?.discount_amount > 0 && (
                        <div style={{ display: "flex", justifyContent: "space-between", color: "var(--green)" }}><span>{estimate.loyalty.offer_label}:</span><span>-₹{estimate.loyalty.discount_amount.toFixed(2)}</span></div>
                      )}
                      <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.98rem", fontWeight: 800, marginTop: 4 }}><span>Estimated Total Bill:</span><span>₹{estimate.total_amount.toFixed(2)}</span></div>
                    </div>
                  )}

                  <button className="btn btn-primary" type="submit" style={{ width: "100%" }} disabled={submitting || cart.length === 0}>
                    <Send size={15} /> {submitting ? "Dispatching..." : "Confirm & Dispatch to Chef + Admin"}
                  </button>
                </form>

                <div className="card">
                  <h3 style={{ marginTop: 0 }}>Recent Floor Orders</h3>
                  <div style={{ display: "flex", flexDirection: "column", gap: "0.55rem" }}>
                    {ordersData.floor_orders.slice(0, 8).map((o) => (
                      <div key={o.id} className="card-soft" style={{ fontSize: "0.83rem" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700 }}>
                          <span>{o.order_code} • {o.table_code} ({o.customer_name})</span>
                          <span className={`badge ${o.status === "COMPLETED" || o.status === "READY" ? "badge-green" : "badge-amber"}`}>{o.status}</span>
                        </div>
                        <div style={{ color: "var(--muted)", marginTop: 3 }}>{o.items.map((i) => `${i.quantity}x ${i.name}`).join(", ")}</div>
                        <div style={{ marginTop: 3, fontSize: "0.76rem", color: "var(--muted)" }}>
                          Est: {o.estimated_prep_minutes}m • Total: ₹{o.total_amount.toFixed(2)}{o.accepted_chef_name ? ` • Chef: ${o.accepted_chef_name}` : ""}
                        </div>
                      </div>
                    ))}
                  </div>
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
