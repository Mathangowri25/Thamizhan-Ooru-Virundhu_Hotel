import { useEffect, useRef, useState } from "react";
import { Clock, MapPin, Pause, Play, Quote, Sparkles, Star, UtensilsCrossed } from "lucide-react";
import { apiFetch } from "./api";
import Tilt3DCard from "./Tilt3DCard";

export default function HotelOverviewSection({ compact = false, portalTitle = null }) {
  const [info, setInfo] = useState(null);
  const [specials, setSpecials] = useState([]);
  const [expanded, setExpanded] = useState(!compact);
  const [playing, setPlaying] = useState(true);
  const videoRef = useRef(null);

  useEffect(() => {
    apiFetch("/api/restaurant/info").then(setInfo).catch(() => {});
    apiFetch("/api/restaurant/menu")
      .then((d) => {
        const list = (d.items || []).filter((i) => i.is_specialty);
        const seen = new Set();
        const unique = [];
        for (const item of list) {
          if (!seen.has(item.name)) {
            seen.add(item.name);
            unique.push(item);
          }
        }
        setSpecials(unique.slice(0, 6));
      })
      .catch(() => {});
  }, []);

  function toggleVideo() {
    const v = videoRef.current;
    if (!v) return;
    if (v.paused) {
      v.play().catch(() => {});
      setPlaying(true);
    } else {
      v.pause();
      setPlaying(false);
    }
  }

  if (!info) return null;

  return (
    <section
      className="card"
      style={{
        padding: 0,
        overflow: "hidden",
        marginBottom: "1.35rem",
        border: "1px solid #d9cbb3",
      }}
    >
      {/* Hero with Live Culinary Video + 3D Gesture Info */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: expanded ? "repeat(auto-fit, minmax(290px, 1fr))" : "1fr",
          background: "linear-gradient(135deg, #1b4332 0%, #0f291e 100%)",
          color: "#fff",
        }}
      >
        <div style={{ padding: expanded ? "1.6rem 1.75rem" : "0.95rem 1.25rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: "0.5rem" }}>
            <span className="badge" style={{ background: "#fef3c7", color: "#92400e" }}>
              <Star size={13} fill="#d97706" color="#d97706" /> {info.rating?.toFixed(1)} / 5.0 ({info.rating_count?.toLocaleString()}+ Reviews)
            </span>
            <span className="badge" style={{ background: "rgba(255,255,255,0.16)", color: "#fff" }}>
              <MapPin size={13} /> {info.location || "Gobichettipalayam"}
            </span>
            <span className="badge" style={{ background: "rgba(255,255,255,0.16)", color: "#fef3c7" }}>
              <Clock size={13} /> {info.operating_start} AM – {info.operating_end} PM
            </span>
            {portalTitle && (
              <span className="badge" style={{ background: "#d97706", color: "#fff" }}>
                {portalTitle}
              </span>
            )}
          </div>

          <h1 style={{ margin: "0.2rem 0", fontSize: expanded ? "1.85rem" : "1.3rem", lineHeight: 1.2 }}>
            {info.name}
          </h1>
          <div style={{ color: "#fde68a", fontWeight: 600, fontSize: "0.92rem", marginBottom: "0.55rem" }}>
            {info.tagline}
          </div>

          {expanded && (
            <>
              <p style={{ margin: "0 0 0.85rem", opacity: 0.92, fontSize: "0.9rem", lineHeight: 1.55 }}>
                {info.description}
              </p>

              <div
                style={{
                  background: "rgba(255, 255, 255, 0.1)",
                  borderLeft: "4px solid #f59e0b",
                  padding: "0.65rem 0.9rem",
                  borderRadius: "0 10px 10px 0",
                  marginBottom: "0.85rem",
                }}
              >
                <div style={{ fontSize: "0.95rem", fontWeight: 700, color: "#fef3c7" }}>
                  <Quote size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />
                  {info.tamil_quote}
                </div>
                <div style={{ fontSize: "0.76rem", opacity: 0.85, marginTop: 2 }}>
                  “Those who serve wholesome food give life itself — Tamil hospitality served with love.”
                </div>
              </div>
            </>
          )}

          {compact && (
            <button
              type="button"
              className="btn btn-sm"
              style={{ background: "rgba(255,255,255,0.18)", color: "#fff", border: "1px solid rgba(255,255,255,0.28)" }}
              onClick={() => setExpanded((e) => !e)}
            >
              {expanded ? "Hide Full Hotel Overview ▲" : "View Hotel Video, Tamil Quote & Special Dishes ▼"}
            </button>
          )}
        </div>

        {expanded && (
          <div style={{ position: "relative", minHeight: 240, overflow: "hidden", background: "#0b1e16" }}>
            <video
              ref={videoRef}
              src="/videos/virundhu_showcase.webm"
              poster="/dishes/hero_virundhu.jpg"
              autoPlay
              loop
              muted
              playsInline
              style={{ width: "100%", height: "100%", objectFit: "cover", display: "block", maxHeight: 350 }}
            />
            <button
              type="button"
              onClick={toggleVideo}
              title={playing ? "Pause showcase video" : "Play showcase video"}
              style={{
                position: "absolute",
                bottom: 12,
                right: 12,
                background: "rgba(17, 40, 32, 0.8)",
                color: "#fef3c7",
                border: "1px solid rgba(255,255,255,0.25)",
                borderRadius: 999,
                padding: "0.38rem 0.75rem",
                display: "flex",
                alignItems: "center",
                gap: 5,
                fontSize: "0.76rem",
                fontWeight: 700,
                cursor: "pointer",
              }}
            >
              {playing ? <Pause size={13} /> : <Play size={13} />}
              {playing ? "Live Virundhu Reel" : "Play Reel"}
            </button>
          </div>
        )}
      </div>

      {/* Special Dishes 3D Animated Cards */}
      {expanded && (
        <div style={{ padding: "1.15rem 1.35rem", background: "#fffcf7" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8, marginBottom: "0.85rem" }}>
            <div style={{ fontWeight: 800, fontSize: "1rem", display: "flex", alignItems: "center", gap: 6 }}>
              <UtensilsCrossed size={17} color="var(--primary)" />
              Hotel Signature &amp; Special Dishes — Gobichettipalayam
            </div>
            <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
              {info.hotel_specialties?.slice(0, 3).map((sp) => (
                <span key={sp} className="badge badge-amber">
                  <Sparkles size={11} /> {sp}
                </span>
              ))}
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(185px, 1fr))", gap: "0.8rem" }}>
            {specials.map((dish) => (
              <Tilt3DCard key={`${dish.category}-${dish.id}`} className="card-soft" style={{ padding: 0, overflow: "hidden" }}>
                <div className="dish-photo-wrap">
                  <img
                    src={dish.image_url}
                    alt={dish.name}
                    className="dish-photo-img anim-ken-burns"
                    style={{ height: 112 }}
                  />
                </div>
                <div style={{ padding: "0.55rem 0.7rem" }}>
                  <div style={{ fontWeight: 700, fontSize: "0.86rem" }}>
                    {dish.emoji} {dish.name}
                  </div>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.8rem", marginTop: 3 }}>
                    <span style={{ color: "var(--muted)" }}>{dish.category}</span>
                    <strong style={{ color: "var(--primary)" }}>₹{dish.price.toFixed(0)}</strong>
                  </div>
                </div>
              </Tilt3DCard>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
