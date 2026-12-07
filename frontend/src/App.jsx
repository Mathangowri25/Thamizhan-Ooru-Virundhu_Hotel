import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import HotelFooter from "./components/HotelFooter";
import AdminPortal from "./pages/AdminPortal";
import ChefPortal from "./pages/ChefPortal";
import CustomerPreOrderPortal from "./pages/CustomerPreOrderPortal";
import LandingPage from "./pages/LandingPage";
import TableQRPage from "./pages/TableQRPage";
import WaiterPortal from "./pages/WaiterPortal";

export default function App() {
  return (
    <BrowserRouter>
      <header className="topbar">
        <div className="topbar-inner">
          <NavLink to="/" className="brand">
            <span className="brand-badge">🌿</span>
            <div>
              <div style={{ fontSize: "0.98rem", lineHeight: 1.15 }}>
                Thamizhan Ooru Virundhu <span style={{ color: "var(--primary)", fontSize: "0.86rem" }}>தமிழன் ஊரு விருந்து</span>
              </div>
              <div style={{ fontSize: "0.72rem", color: "var(--muted)", fontWeight: 500 }}>
                Gobichettipalayam • 4.8 ★ Food Hotel &amp; Pre-Order System
              </div>
            </div>
          </NavLink>

          <nav className="nav-links">
            <NavLink to="/" end className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
              Overview &amp; Menu
            </NavLink>
            <NavLink to="/waiter" className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
              Waiter
            </NavLink>
            <NavLink to="/chef" className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
              Chef
            </NavLink>
            <NavLink to="/customer" className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
              Customer
            </NavLink>
            <NavLink to="/admin" className={({ isActive }) => `nav-pill ${isActive ? "active" : ""}`}>
              Admin
            </NavLink>
          </nav>
        </div>
      </header>

      <main style={{ minHeight: "calc(100vh - 280px)" }}>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/waiter" element={<WaiterPortal />} />
          <Route path="/chef" element={<ChefPortal />} />
          <Route path="/customer" element={<CustomerPreOrderPortal />} />
          <Route path="/preorder" element={<CustomerPreOrderPortal />} />
          <Route path="/admin" element={<AdminPortal />} />
          <Route path="/table/:qrToken" element={<TableQRPage />} />
        </Routes>
      </main>

      <HotelFooter />
    </BrowserRouter>
  );
}
