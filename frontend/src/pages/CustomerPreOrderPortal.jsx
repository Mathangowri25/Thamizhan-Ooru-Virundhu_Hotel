import { useCallback, useEffect, useState } from "react";
import { Calendar, Clock, History, LogOut, Plus, Sparkles, Trash2, Utensils } from "lucide-react";
import ChatbotWidget from "../components/ChatbotWidget";
import FloorPlanGrid from "../components/FloorPlanGrid";
import HotelOverviewSection from "../components/HotelOverviewSection";
import MenuCatalogBrowser from "../components/MenuCatalogBrowser";
import PortalAuthCard from "../components/PortalAuthCard";
import { apiFetch, clearPortalAuth, getPortalAuth, usePortalWebSocket } from "../lib/api";

export default function CustomerPreOrderPortal() {
  const [auth, setAuth] = useState(() => getPortalAuth("customer"));
  const [showAuthModal, setShowAuthModal] = useState(false);

  const [info, setInfo] = useState(null);
  const [menu, setMenu] = useState([]);
  const [categories, setCategories] = useState([]);
  const [tables, setTables] = useState([]);
  const [historyData, setHistoryData] = useState(null);
  const [publicRecs, setPublicRecs] = useState([]);

  const [bookingDate, setBookingDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [timeSlot, setTimeSlot] = useState("19:00");
  const [selectedTable, setSelectedTable] = useState(null);
  const [partySize, setPartySize] = useState(2);
  const [bookingType, setBookingType] = useState("TABLE_PLUS_PREORDER");
  const [guestName, setGuestName] = useState("");
  const [guestPhone, setGuestPhone] = useState("");
  const [notes, setNotes] = useState("");
  const [cart, setCart] = useState(() => {
    try {
      const prefill = sessionStorage.getItem("sr_prefill_cart");
      if (prefill) {
        sessionStorage.removeItem("sr_prefill_cart");
        return JSON.parse(prefill);
      }
    } catch {
      // ignore
    }
    return [];
  });
  const [estimate, setEstimate] = useState(null);
  const [toast, setToast] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 5000);
  };

  const loadTablesAndMenu = useCallback(async () => {
    try {
      const [infoRes, menuRes, tablesRes] = await Promise.all([
        apiFetch("/api/restaurant/info"),
        apiFetch("/api/restaurant/menu"),
        apiFetch(`/api/restaurant/tables?booking_date=${bookingDate}&time_slot=${timeSlot}`),
      ]);
      setInfo(infoRes);
      setMenu(menuRes.items || []);
      setCategories(menuRes.categories || []);
      setTables(tablesRes.tables || []);
      if (selectedTable) {
        const refreshed = (tablesRes.tables || []).find((t) => t.id === selectedTable.id);
        if (refreshed?.status === "BOOKED") {
          setSelectedTable(null);
        }
      }
    } catch {
      // ignore
    }
  }, [bookingDate, timeSlot, selectedTable]);

  const loadCustomerHistory = useCallback(async () => {
    if (!auth?.access_token) {
      setHistoryData(null);
      apiFetch("/api/customer/recommendations")
        .then((r) => setPublicRecs(r.recommendations || []))
        .catch(() => {});
      return;
    }
    try {
      const res = await apiFetch("/api/customer/history", { token: auth.access_token });
      setHistoryData(res);
    } catch (err) {
      if (err.message.includes("401")) {
        clearPortalAuth("customer");
        setAuth(null);
      }
    }
  }, [auth?.access_token]);

  useEffect(() => {
    loadTablesAndMenu();
  }, [loadTablesAndMenu]);

  useEffect(() => {
    loadCustomerHistory();
  }, [loadCustomerHistory]);

  const wsConnected = usePortalWebSocket("customer", (msg) => {
    if (["table_updated", "menu_updated", "order_updated"].includes(msg.event)) {
      loadTablesAndMenu();
      if (auth?.access_token) loadCustomerHistory();
      if (msg.event === "table_updated") {
        showToast(`Floor Plan Updated: ${msg.data.table_code} is now Red (Booked) for ${msg.data.time_slot}`);
      } else if (msg.event === "menu_updated") {
        showToast("Live Inventory Sync: Menu availability refreshed!");
      }
    }
  });

  useEffect(() => {
    if (bookingType !== "TABLE_PLUS_PREORDER" || cart.length === 0) {
      setEstimate(null);
      return;
    }
    const phone = auth?.user?.phone || guestPhone;
    apiFetch(`/api/restaurant/estimate-order?customer_phone=${encodeURIComponent(phone || "")}`, {
      method: "POST",
      body: cart.map((c) => ({ menu_item_id: c.menu_item.id, quantity: c.quantity })),
    })
      .then(setEstimate)
      .catch(() => {});
  }, [cart, bookingType, auth?.user?.phone, guestPhone]);

  function addToCart(item) {
    if (!item.is_available) return;
    setBookingType("TABLE_PLUS_PREORDER");
    setCart((prev) => {
      const existing = prev.find((c) => c.menu_item.id === item.id);
      if (existing) {
        return prev.map((c) =>
          c.menu_item.id === item.id ? { ...c, quantity: c.quantity + 1 } : c
        );
      }
      return [...prev, { menu_item: item, quantity: 1 }];
    });
  }

  function updateQty(menuId, delta) {
    setCart((prev) =>
      prev
        .map((c) => (c.menu_item.id === menuId ? { ...c, quantity: c.quantity + delta } : c))
        .filter((c) => c.quantity > 0)
    );
  }

  async function handleConfirmBooking(e) {
    e.preventDefault();
    if (!selectedTable) {
      showToast("Please select a Green (Available) table on the floor plan.");
      return;
    }
    if (!auth && (!guestName.trim() || !guestPhone.trim())) {
      showToast("Please sign in or provide your name & phone number.");
      return;
    }
    if (bookingType === "TABLE_PLUS_PREORDER" && cart.length === 0) {
      showToast("Add at least one dish or switch to Table-Only Booking.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await apiFetch("/api/customer/reservations", {
        method: "POST",
        token: auth?.access_token,
        body: {
          customer_name: auth ? auth.user.full_name : guestName.trim(),
          customer_phone: auth ? auth.user.phone : guestPhone.trim(),
          table_id: selectedTable.id,
          booking_date: bookingDate,
          time_slot: timeSlot,
          party_size: Number(partySize),
          booking_type: bookingType,
          items:
            bookingType === "TABLE_PLUS_PREORDER"
              ? cart.map((c) => ({ menu_item_id: c.menu_item.id, quantity: c.quantity }))
              : [],
          notes: notes.trim(),
        },
      });
      showToast(
        `Reservation confirmed for ${selectedTable.table_code} at ${timeSlot}! ${
          res.order ? `Pre-Order ${res.order.order_code} sent to Chef.` : ""
        }`
      );
      setSelectedTable(null);
      setCart([]);
      setNotes("");
      loadTablesAndMenu();
      loadCustomerHistory();
    } catch (err) {
      showToast(`Error: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  }

  if (showAuthModal && !auth) {
    return (
      <div className="container">
        <HotelOverviewSection compact={true} portalTitle="Customer Portal" />
        <button type="button" className="btn btn-outline btn-sm" onClick={() => setShowAuthModal(false)}>
          ← Back to Table Booking
        </button>
        <PortalAuthCard
          role="customer"
          title="Customer One-Time Sign-Up & Returning Login"
          subtitle="Returning guests log in without re-registering to unlock visit history, past food orders, and loyalty rewards."
          onAuthenticated={(data) => {
            setAuth(data);
            setShowAuthModal(false);
          }}
        />
      </div>
    );
  }

  const recommendations = historyData?.recommendations || publicRecs;

  return (
    <div className="container">
      {toast && <div className="toast-banner">{toast}</div>}

      <HotelOverviewSection compact={true} portalTitle="Customer Pre-Order Portal" />

      {/* Top Account & Loyalty Bar */}
      <div className="card" style={{ marginBottom: "1.25rem", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "1rem", alignItems: "center" }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <h2 style={{ margin: 0 }}>Pre-Order &amp; Table Booking</h2>
            <span className="badge badge-green">{wsConnected ? "Live Red/Green Sync" : "Syncing"}</span>
            {info && (
              <span className="badge badge-blue">
                <Clock size={12} /> Hours: {info.operating_start} AM – {info.operating_end} PM
              </span>
            )}
          </div>
          {auth ? (
            <div style={{ color: "var(--muted)", fontSize: "0.88rem", marginTop: 4 }}>
              Welcome back, <strong>{historyData?.customer?.full_name || auth.user.full_name}</strong> ({auth.user.phone}) •{" "}
              Visits: <strong>{historyData?.customer?.visit_count ?? auth.user.visit_count}</strong> •{" "}
              <span className="badge badge-amber">
                <Sparkles size={12} /> {historyData?.loyalty?.offer_label || historyData?.loyalty?.tier || "Loyalty Member"}
              </span>
            </div>
          ) : (
            <div style={{ color: "var(--muted)", fontSize: "0.88rem", marginTop: 4 }}>
              Log in once to track visit counts, loyalty discounts, and past food orders — or book directly below or via the AI Chatbot!
            </div>
          )}
        </div>

        <div style={{ display: "flex", gap: "0.55rem" }}>
          {auth ? (
            <button
              type="button"
              className="btn btn-outline btn-sm"
              onClick={() => {
                clearPortalAuth("customer");
                setAuth(null);
              }}
            >
              <LogOut size={14} /> Logout
            </button>
          ) : (
            <button type="button" className="btn btn-primary btn-sm" onClick={() => setShowAuthModal(true)}>
              Returning Customer Login / One-Time Sign-Up
            </button>
          )}
        </div>
      </div>

      {/* Time-Slot Selector & Floor Plan */}
      <div className="card" style={{ marginBottom: "1.5rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "1rem", alignItems: "flex-end", marginBottom: "1rem" }}>
          <div>
            <h3 style={{ margin: "0 0 0.25rem" }}>1. Choose Date, Time Slot &amp; Table</h3>
            <p style={{ margin: 0, color: "var(--muted)", fontSize: "0.86rem" }}>
              Select a Green table below. Red tables are already booked for the chosen slot.
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
            <div>
              <label className="label">
                <Calendar size={12} /> Date
              </label>
              <input
                type="date"
                className="input"
                value={bookingDate}
                onChange={(e) => setBookingDate(e.target.value)}
              />
            </div>
            <div>
              <label className="label">
                <Clock size={12} /> Time Slot
              </label>
              <select className="select" value={timeSlot} onChange={(e) => setTimeSlot(e.target.value)}>
                {(info?.time_slots || [{ value: "18:00", label: "6:00 PM" }, { value: "19:00", label: "7:00 PM" }, { value: "20:00", label: "8:00 PM" }]).map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <FloorPlanGrid
          tables={tables}
          selectedTableId={selectedTable?.id}
          onSelectTable={(t) => {
            setSelectedTable(t);
            setPartySize((prev) => Math.min(prev, t.capacity));
          }}
        />
      </div>

      {/* History-Driven Personalized Recommendations */}
      {recommendations.length > 0 && (
        <div className="card-soft" style={{ marginBottom: "1.5rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: "0.65rem" }}>
            <Sparkles size={17} color="var(--accent)" />
            <strong>
              {auth ? "Personalized Suggestions Based on Your Visit History" : "Gobichettipalayam Chef's Recommendations"}
            </strong>
            {historyData?.loyalty?.next_milestone && (
              <span style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                ({historyData.loyalty.next_milestone})
              </span>
            )}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))", gap: "0.75rem" }}>
            {recommendations.map((rec) => (
              <div key={`${rec.category}-${rec.id}`} className="card" style={{ padding: 0, overflow: "hidden" }}>
                <img src={rec.image_url} alt={rec.name} style={{ width: "100%", height: 105, objectFit: "cover", display: "block" }} />
                <div style={{ padding: "0.75rem" }}>
                  <span className="badge badge-amber" style={{ marginBottom: 6 }}>
                    {rec.recommendation_reason}
                  </span>
                  <div style={{ fontWeight: 700 }}>
                    {rec.emoji} {rec.name} — ₹{rec.price.toFixed(0)}
                  </div>
                  <div style={{ fontSize: "0.78rem", color: "var(--muted)", margin: "0.25rem 0 0.5rem" }}>
                    {rec.health_benefits}
                  </div>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    disabled={!rec.is_available}
                    onClick={() => addToCart(rec)}
                  >
                    <Plus size={13} /> Quick Pre-Order
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="split-layout">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>
            <Utensils size={18} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />
            2. Optional Pre-Order Menu ({menu.length} Dishes with Photos)
          </h3>
          <MenuCatalogBrowser
            items={menu}
            categories={categories}
            onSelectDish={addToCart}
            actionLabel="Add to Pre-Order"
            compactImage={true}
          />
        </div>

        {/* Booking Confirmation Form */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
          <form className="card" onSubmit={handleConfirmBooking}>
            <h3 style={{ marginTop: 0 }}>3. Confirm Reservation &amp; Place Order</h3>

            <div className="card-soft" style={{ marginBottom: "0.85rem", fontSize: "0.88rem" }}>
              <div>
                Selected Slot: <strong>{bookingDate} at {timeSlot}</strong>
              </div>
              <div>
                Selected Table:{" "}
                {selectedTable ? (
                  <strong style={{ color: "var(--green)" }}>
                    {selectedTable.table_code} ({selectedTable.label}, max {selectedTable.capacity})
                  </strong>
                ) : (
                  <span style={{ color: "var(--red)" }}>None selected yet (click a Green table)</span>
                )}
              </div>
            </div>

            {!auth && (
              <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem", marginBottom: "0.75rem" }}>
                <div>
                  <label className="label">Your Full Name</label>
                  <input className="input" required value={guestName} onChange={(e) => setGuestName(e.target.value)} placeholder="e.g. Karthik Raja" />
                </div>
                <div>
                  <label className="label">Phone Number</label>
                  <input className="input" required value={guestPhone} onChange={(e) => setGuestPhone(e.target.value)} placeholder="e.g. 9876543210" />
                </div>
              </div>
            )}

            <div style={{ display: "flex", gap: "0.75rem", marginBottom: "0.75rem" }}>
              <div style={{ flex: 1 }}>
                <label className="label">Party Size</label>
                <input
                  type="number"
                  min="1"
                  max={selectedTable?.capacity || 10}
                  className="input"
                  value={partySize}
                  onChange={(e) => setPartySize(e.target.value)}
                />
              </div>
              <div style={{ flex: 1.4 }}>
                <label className="label">Booking Option</label>
                <select className="select" value={bookingType} onChange={(e) => setBookingType(e.target.value)}>
                  <option value="TABLE_PLUS_PREORDER">Table + Pre-Order Food</option>
                  <option value="TABLE_ONLY">Table-Only Booking</option>
                </select>
              </div>
            </div>

            <div style={{ marginBottom: "0.75rem" }}>
              <label className="label">Arrival Notes (Optional)</label>
              <input className="input" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Banana leaf preference, family celebration..." />
            </div>

            {bookingType === "TABLE_PLUS_PREORDER" && (
              <div style={{ marginBottom: "0.85rem" }}>
                <div style={{ fontWeight: 700, fontSize: "0.88rem", marginBottom: 6 }}>
                  Pre-Order Cart ({cart.length})
                </div>
                {cart.length === 0 ? (
                  <p style={{ fontSize: "0.83rem", color: "var(--muted)", margin: 0 }}>
                    Add dishes from the menu, or switch to Table-Only Booking.
                  </p>
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    {cart.map((c) => (
                      <div key={c.menu_item.id} className="card-soft" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.45rem 0.65rem" }}>
                        <span style={{ fontSize: "0.85rem", fontWeight: 600 }}>
                          {c.menu_item.emoji} {c.menu_item.name} (₹{c.menu_item.price.toFixed(0)})
                        </span>
                        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                          <button type="button" className="btn btn-outline btn-sm" onClick={() => updateQty(c.menu_item.id, -1)}>-</button>
                          <strong>{c.quantity}</strong>
                          <button type="button" className="btn btn-outline btn-sm" onClick={() => updateQty(c.menu_item.id, 1)}>+</button>
                          <button type="button" className="btn btn-outline btn-sm" onClick={() => updateQty(c.menu_item.id, -c.quantity)}><Trash2 size={12} /></button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {estimate && (
                  <div className="card-soft" style={{ marginTop: 8, fontSize: "0.85rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between" }}>
                      <span>Dynamic Kitchen Prep Estimate:</span>
                      <strong>~{estimate.estimated_prep_minutes} mins</strong>
                    </div>
                    {estimate.loyalty?.discount_amount > 0 && (
                      <div style={{ display: "flex", justifyContent: "space-between", color: "var(--green)" }}>
                        <span>{estimate.loyalty.offer_label}:</span>
                        <span>-₹{estimate.loyalty.discount_amount.toFixed(2)}</span>
                      </div>
                    )}
                    <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 800, fontSize: "0.96rem" }}>
                      <span>Total Pre-Order Bill:</span>
                      <span>₹{estimate.total_amount.toFixed(2)}</span>
                    </div>
                  </div>
                )}
              </div>
            )}

            <button className="btn btn-primary" type="submit" style={{ width: "100%" }} disabled={submitting || !selectedTable}>
              {submitting ? "Confirming..." : bookingType === "TABLE_ONLY" ? "Confirm Table-Only Booking" : "Confirm Table + Place Pre-Order"}
            </button>
          </form>

          {historyData && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>
                <History size={18} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />
                Your Visit &amp; Order History ({historyData.customer.visit_count} Visits)
              </h3>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
                {historyData.reservations.map((r) => (
                  <div key={r.id} className="card-soft" style={{ fontSize: "0.83rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700 }}>
                      <span>
                        {r.table_code} • {r.booking_date} at {r.time_slot}
                      </span>
                      <span className={`badge ${r.status === "CONFIRMED" ? "badge-green" : "badge-gray"}`}>{r.status}</span>
                    </div>
                    <div style={{ color: "var(--muted)", marginTop: 2 }}>
                      {r.booking_type === "TABLE_PLUS_PREORDER" ? "Table + Pre-Order" : "Table-Only"} • Via {r.booked_via}
                    </div>
                    {r.orders?.map((o) => (
                      <div key={o.id} style={{ marginTop: 4, fontSize: "0.8rem" }}>
                        Order {o.order_code}: {o.items.map((i) => `${i.quantity}x ${i.name}`).join(", ")} (₹{o.total_amount.toFixed(2)} — {o.status})
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      <ChatbotWidget
        token={auth?.access_token}
        autoOpen={true}
        onBookingCreated={() => {
          loadTablesAndMenu();
          loadCustomerHistory();
          showToast("AI Chatbot confirmed your booking! Floor plan & kitchen updated live.");
        }}
      />
    </div>
  );
}
