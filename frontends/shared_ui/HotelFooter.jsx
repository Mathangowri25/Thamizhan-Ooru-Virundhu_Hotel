import { useEffect, useState } from "react";
import { Clock, Mail, MapPin, Phone, Star } from "lucide-react";
import { apiFetch } from "./api";

const PORTAL_URLS = [
  { label: "🧑‍💼 Waiter App (:5174)", href: "http://localhost:5174" },
  { label: "👨‍🍳 Chef Kitchen App (:5175)", href: "http://localhost:5175" },
  { label: "🍽️ Customer Pre-Order App (:5176)", href: "http://localhost:5176" },
  { label: "🛡️ Admin Manager App (:5177)", href: "http://localhost:5177" },
];

export default function HotelFooter() {
  const [info, setInfo] = useState(null);

  useEffect(() => {
    apiFetch("/api/restaurant/info").then(setInfo).catch(() => {});
  }, []);

  return (
    <footer
      style={{
        background: "#112820",
        color: "#e6ece8",
        marginTop: "2.5rem",
        borderTop: "4px solid #d97706",
        width: "100%",
      }}
    >
      <div
        style={{
          maxWidth: 1280,
          margin: "0 auto",
          padding: "2rem 1rem 1.4rem",
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))",
          gap: "1.35rem",
        }}
      >
        <div>
          <h3 style={{ margin: "0 0 0.5rem", color: "#fef3c7" }}>
            {info?.name || "Thamizhan Ooru Virundhu (தமிழன் ஊரு விருந்து)"}
          </h3>
          <p style={{ margin: "0 0 0.75rem", fontSize: "0.86rem", color: "#bfd0c7" }}>
            {info?.tagline || "Authentic Kongunadu & Traditional Tamil Hospitality — Gobichettipalayam"}
          </p>
          <div className="badge" style={{ background: "rgba(254, 243, 199, 0.15)", color: "#fde68a" }}>
            <Star size={13} fill="#f59e0b" color="#f59e0b" /> {info?.rating?.toFixed(1) || "4.8"} Rating •{" "}
            {info?.rating_count?.toLocaleString() || "2,480"}+ Happy Diners
          </div>
        </div>

        <div>
          <h4 style={{ margin: "0 0 0.65rem", color: "#fff" }}>Contact Details</h4>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.45rem", fontSize: "0.85rem", color: "#cfe0d7" }}>
            <div>
              <MapPin size={14} style={{ verticalAlign: "text-bottom", marginRight: 6, color: "#fbbf24" }} />
              {info?.address || "108 Sathy Main Road, Near Bus Stand, Gobichettipalayam, Erode, Tamil Nadu 638452"}
            </div>
            <div>
              <Phone size={14} style={{ verticalAlign: "text-bottom", marginRight: 6, color: "#fbbf24" }} />
              {info?.phone || "+91 98422 77450"}
            </div>
            <div>
              <Mail size={14} style={{ verticalAlign: "text-bottom", marginRight: 6, color: "#fbbf24" }} />
              {info?.email || "virundhu@thamizhanooru.in"}
            </div>
            <div>
              <Clock size={14} style={{ verticalAlign: "text-bottom", marginRight: 6, color: "#fbbf24" }} />
              Working Hours: {info?.operating_start || "06:30"} AM – {info?.operating_end || "22:30"} PM (Mon – Sun)
            </div>
          </div>
        </div>

        <div>
          <h4 style={{ margin: "0 0 0.65rem", color: "#fff" }}>Independent Hotel Portals</h4>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.42rem", fontSize: "0.85rem" }}>
            {PORTAL_URLS.map((p) => (
              <a key={p.href} href={p.href} style={{ color: "#fde68a" }}>
                {p.label}
              </a>
            ))}
          </div>
        </div>
      </div>

      <div
        style={{
          borderTop: "1px solid rgba(255,255,255,0.12)",
          textAlign: "center",
          padding: "0.85rem 1rem",
          fontSize: "0.78rem",
          color: "#9db4a8",
        }}
      >
        © {new Date().getFullYear()} Thamizhan Ooru Virundhu (தமிழன் ஊரு விருந்து), Gobichettipalayam. All rights reserved.
      </div>
    </footer>
  );
}
