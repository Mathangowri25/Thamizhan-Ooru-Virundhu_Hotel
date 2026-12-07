import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ChefHat, QrCode, ShieldCheck, ShoppingBag, UserCheck, Utensils } from "lucide-react";
import HotelOverviewSection from "../components/HotelOverviewSection";
import MenuCatalogBrowser from "../components/MenuCatalogBrowser";
import { apiFetch } from "../lib/api";

export default function LandingPage() {
  const navigate = useNavigate();
  const [menuData, setMenuData] = useState({ kitchen_load: null, categories: [], items: [] });
  const [qrTables, setQrTables] = useState([]);
  const [selectedCart, setSelectedCart] = useState([]);

  useEffect(() => {
    apiFetch("/api/restaurant/menu").then(setMenuData).catch(() => {});
    apiFetch("/api/admin/qr-codes")
      .then((d) => setQrTables(d.tables || []))
      .catch(() => {});
  }, []);

  function addDishToOrder(item) {
    setSelectedCart((prev) => {
      const existing = prev.find((c) => c.menu_item.id === item.id);
      if (existing) {
        return prev.map((c) =>
          c.menu_item.id === item.id ? { ...c, quantity: c.quantity + 1 } : c
        );
      }
      return [...prev, { menu_item: item, quantity: 1 }];
    });
  }

  function proceedToCustomerOrder() {
    sessionStorage.setItem("sr_prefill_cart", JSON.stringify(selectedCart));
    navigate("/customer");
  }

  const portals = [
    {
      to: "/waiter",
      icon: <UserCheck size={24} />,
      title: "Waiter Portal",
      badge: "Individual Sign-Up & Login",
      desc: "Capture customer name, phone & table, browse full menu with photos & health benefits, calculate dynamic prep time & ₹ bill, and dispatch simultaneously to Chef & Admin.",
      color: "#14533e",
    },
    {
      to: "/chef",
      icon: <ChefHat size={24} />,
      title: "Chef (Kitchen) Portal",
      badge: "2 Segregated Queues",
      desc: "Separate Waiter Dine-In vs Scheduled Pre-Orders queues, real-time notifications, prep duration acceptance, pre-order verification, and dish completion logging.",
      color: "#b45309",
    },
    {
      to: "/customer",
      icon: <Utensils size={24} />,
      title: "Customer Pre-Order Portal",
      badge: "One-Time Login + AI Chatbot",
      desc: "Interactive 7-table Red/Green availability floor plan, Table-Only or Table + Pre-Order Food, visit history, loyalty offers, and embedded AI booking chatbot.",
      color: "#0f766e",
    },
    {
      to: "/admin",
      icon: <ShieldCheck size={24} />,
      title: "Admin / Manager Portal",
      badge: "Restricted (Max 2 Admins)",
      desc: "Unified live order tracking, reservation & consumption logs, waiter/chef performance counts, automated inventory-to-menu sync, and table QR codes.",
      color: "#1e3a8a",
    },
  ];

  const totalItems = selectedCart.reduce((s, c) => s + c.quantity, 0);
  const totalAmount = selectedCart.reduce((s, c) => s + c.menu_item.price * c.quantity, 0);

  return (
    <div className="container">
      {/* Full Hotel Overview: Info, Location, Rating, Special Dishes, Working Hours, Tamil Quote */}
      <HotelOverviewSection compact={false} />

      {/* Four Dedicated Portals */}
      <h2 style={{ marginBottom: "0.75rem" }}>Dedicated Hotel Portals</h2>
      <div className="grid-4" style={{ marginBottom: "1.75rem" }}>
        {portals.map((p) => (
          <Link key={p.to} to={p.to} className="card" style={{ display: "flex", flexDirection: "column", gap: "0.55rem" }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 6 }}>
              <div
                style={{
                  width: 42,
                  height: 42,
                  borderRadius: 12,
                  background: p.color,
                  color: "#fff",
                  display: "grid",
                  placeItems: "center",
                }}
              >
                {p.icon}
              </div>
              <span className="badge badge-amber">{p.badge}</span>
            </div>
            <h3 style={{ margin: 0, fontSize: "1.12rem" }}>{p.title}</h3>
            <p style={{ margin: 0, color: "var(--muted)", fontSize: "0.84rem" }}>{p.desc}</p>
            <div style={{ marginTop: "auto", fontWeight: 700, color: p.color, fontSize: "0.86rem" }}>
              Open {p.title} →
            </div>
          </Link>
        ))}
      </div>

      {/* Complete Realistic Food Hotel Menu with Photos, Prices & Place Order */}
      <div className="card" style={{ marginBottom: "1.5rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem", marginBottom: "0.85rem" }}>
          <div>
            <h2 style={{ margin: 0 }}>Complete Food Hotel Menu ({menuData.items.length} Dishes)</h2>
            <p style={{ margin: "0.2rem 0 0", color: "var(--muted)", fontSize: "0.88rem" }}>
              Breakfast, Dosa, Tiffin, Lunch, Rice, Non-Veg, Dinner, Snacks, Beverages, Desserts, Traditional Virundhu &amp; Multi-Cuisine
            </p>
          </div>
          {totalItems > 0 && (
            <button type="button" className="btn btn-accent" onClick={proceedToCustomerOrder}>
              <ShoppingBag size={16} /> Place Order ({totalItems} items • ₹{totalAmount.toFixed(0)}) →
            </button>
          )}
        </div>

        <MenuCatalogBrowser
          items={menuData.items}
          categories={menuData.categories}
          onSelectDish={addDishToOrder}
          actionLabel="Place Order / Add"
        />
      </div>

      {/* Table-Side QR Self-Ordering Strip */}
      <div className="card">
        <h3 style={{ marginTop: 0 }}>
          <QrCode size={18} style={{ verticalAlign: "text-bottom", marginRight: 6, color: "var(--primary)" }} />
          Table-Side QR Code Self-Ordering (7 Tables)
        </h3>
        <p style={{ color: "var(--muted)", fontSize: "0.88rem", marginTop: 0 }}>
          Seated guests can scan or open any table QR menu to view dish photos, health benefits, and send add-on orders directly to the kitchen.
        </p>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))", gap: "0.6rem" }}>
          {qrTables.map((t) => (
            <Link key={t.id} to={t.qr_path} className="card-soft" style={{ textAlign: "center" }}>
              <div style={{ fontWeight: 800 }}>{t.table_code}</div>
              <div style={{ fontSize: "0.76rem", color: "var(--muted)" }}>
                {t.shape === "large" ? "Large Table (10)" : "Round Table (5)"}
              </div>
              <div style={{ fontSize: "0.78rem", color: "var(--primary)", fontWeight: 700, marginTop: 4 }}>
                Open QR Menu →
              </div>
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}
