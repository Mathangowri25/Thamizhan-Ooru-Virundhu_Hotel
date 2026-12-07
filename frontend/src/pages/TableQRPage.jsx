import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Clock, QrCode, Send, Trash2 } from "lucide-react";
import HotelOverviewSection from "../components/HotelOverviewSection";
import MenuCatalogBrowser from "../components/MenuCatalogBrowser";
import { apiFetch, usePortalWebSocket } from "../lib/api";

export default function TableQRPage() {
  const { qrToken } = useParams();
  const [session, setSession] = useState(null);
  const [error, setError] = useState("");
  const [guestName, setGuestName] = useState("");
  const [guestPhone, setGuestPhone] = useState("");
  const [notes, setNotes] = useState("");
  const [cart, setCart] = useState([]);
  const [toast, setToast] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadSession = useCallback(async () => {
    try {
      const data = await apiFetch(`/api/qr/${qrToken}`);
      setSession(data);
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }, [qrToken]);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  usePortalWebSocket("public", (msg) => {
    if (["menu_updated", "order_created", "order_updated"].includes(msg.event)) {
      loadSession();
    }
  });

  function addItem(item) {
    if (!item.is_available) return;
    setCart((prev) => {
      const found = prev.find((c) => c.menu_item.id === item.id);
      if (found) {
        return prev.map((c) => (c.menu_item.id === item.id ? { ...c, quantity: c.quantity + 1 } : c));
      }
      return [...prev, { menu_item: item, quantity: 1 }];
    });
  }

  function updateQty(id, delta) {
    setCart((prev) =>
      prev
        .map((c) => (c.menu_item.id === id ? { ...c, quantity: c.quantity + delta } : c))
        .filter((c) => c.quantity > 0)
    );
  }

  async function submitQROrder(e) {
    e.preventDefault();
    if (cart.length === 0) return;
    setSubmitting(true);
    try {
      const res = await apiFetch(`/api/qr/${qrToken}/order`, {
        method: "POST",
        body: {
          customer_name: guestName.trim() || `${session.table.table_code} Guest`,
          customer_phone: guestPhone.trim(),
          items: cart.map((c) => ({ menu_item_id: c.menu_item.id, quantity: c.quantity })),
          notes: notes.trim(),
        },
      });
      setToast(`Order ${res.order.order_code} sent directly to the Kitchen! Est: ~${res.order.estimated_prep_minutes} mins.`);
      setTimeout(() => setToast(""), 5000);
      setCart([]);
      setNotes("");
      loadSession();
    } catch (err) {
      setToast(`Error: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  }

  if (error) {
    return (
      <div className="container">
        <div className="card">
          <h2>QR Table Not Found</h2>
          <p>{error}</p>
        </div>
      </div>
    );
  }

  if (!session) {
    return <div className="container">Loading table QR menu...</div>;
  }

  const subtotal = cart.reduce((acc, c) => acc + c.menu_item.price * c.quantity, 0);

  return (
    <div className="container">
      {toast && <div className="toast-banner">{toast}</div>}

      <HotelOverviewSection compact={true} portalTitle={`Table QR: ${session.table.table_code}`} />

      <div className="card" style={{ marginBottom: "1.25rem", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "1rem", alignItems: "center" }}>
        <div>
          <span className="badge badge-amber" style={{ marginBottom: 4 }}>
            <QrCode size={13} /> Table-Side QR Self-Ordering
          </span>
          <h2 style={{ margin: "0.2rem 0" }}>
            {session.table.table_code} — {session.table.label}
          </h2>
          <div style={{ color: "var(--muted)", fontSize: "0.88rem" }}>
            {session.table.zone} • Up to {session.table.capacity} guests • Direct-to-Kitchen Ordering
          </div>
        </div>
        <div className="badge badge-blue">
          <Clock size={13} /> Kitchen Load: {session.kitchen_load.load_level} (+
          {session.kitchen_load.workload_extra_minutes}m)
        </div>
      </div>

      <div className="split-layout">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Browse Menu Photos &amp; Health Benefits</h3>
          <MenuCatalogBrowser
            items={session.menu}
            onSelectDish={addItem}
            actionLabel="Add Add-On Dish"
            compactImage={true}
          />
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
          <form className="card" onSubmit={submitQROrder}>
            <h3 style={{ marginTop: 0 }}>Send Add-On Order to Kitchen</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem", marginBottom: "0.9rem" }}>
              <div>
                <label className="label">Your Name (Optional)</label>
                <input className="input" value={guestName} onChange={(e) => setGuestName(e.target.value)} placeholder={`${session.table.table_code} Guest`} />
              </div>
              <div>
                <label className="label">Phone for Loyalty Points (Optional)</label>
                <input className="input" value={guestPhone} onChange={(e) => setGuestPhone(e.target.value)} placeholder="e.g. 9876543210" />
              </div>
              <div>
                <label className="label">Notes</label>
                <input className="input" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Extra salna, less spicy..." />
              </div>
            </div>

            {cart.length === 0 ? (
              <p style={{ color: "var(--muted)", fontSize: "0.86rem" }}>Select dishes on the left to add them without waiting.</p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: "0.9rem" }}>
                {cart.map((c) => (
                  <div key={c.menu_item.id} className="card-soft" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.45rem 0.65rem" }}>
                    <span style={{ fontWeight: 600, fontSize: "0.85rem" }}>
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
                <div style={{ fontWeight: 800, display: "flex", justifyContent: "space-between", marginTop: 4 }}>
                  <span>Estimated Subtotal:</span>
                  <span>₹{subtotal.toFixed(2)}</span>
                </div>
              </div>
            )}

            <button className="btn btn-primary" type="submit" style={{ width: "100%" }} disabled={submitting || cart.length === 0}>
              <Send size={15} /> {submitting ? "Sending..." : "Place Self-Order to Kitchen"}
            </button>
          </form>

          {session.table_orders?.length > 0 && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Live Orders at {session.table.table_code}</h3>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {session.table_orders.map((o) => (
                  <div key={o.id} className="card-soft" style={{ fontSize: "0.84rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700 }}>
                      <span>{o.order_code}</span>
                      <span className={`badge ${o.status === "COMPLETED" || o.status === "READY" ? "badge-green" : "badge-amber"}`}>
                        {o.status}
                      </span>
                    </div>
                    <div style={{ color: "var(--muted)" }}>
                      {o.items.map((i) => `${i.quantity}x ${i.name}`).join(", ")} • ~{o.estimated_prep_minutes}m
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
