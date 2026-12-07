import { useMemo, useState } from "react";
import { HeartPulse, Plus, Search } from "lucide-react";

export default function MenuCatalogBrowser({
  items = [],
  categories = [],
  onSelectDish,
  actionLabel = "Add to Order",
  compactImage = false,
}) {
  const [selectedCategory, setSelectedCategory] = useState("ALL");
  const [search, setSearch] = useState("");
  const [onlySpecialty, setOnlySpecialty] = useState(false);

  const derivedCategories = useMemo(() => {
    if (categories.length > 0) return categories;
    const set = new Set();
    items.forEach((i) => set.add(i.category));
    return Array.from(set);
  }, [categories, items]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return items.filter((item) => {
      if (selectedCategory !== "ALL" && item.category !== selectedCategory) return false;
      if (onlySpecialty && !item.is_specialty) return false;
      if (q) {
        return (
          item.name.toLowerCase().includes(q) ||
          item.category.toLowerCase().includes(q) ||
          item.health_benefits.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [items, selectedCategory, search, onlySpecialty]);

  return (
    <div>
      {/* Search + Filters */}
      <div
        style={{
          display: "flex",
          gap: "0.65rem",
          flexWrap: "wrap",
          alignItems: "center",
          marginBottom: "0.85rem",
        }}
      >
        <div style={{ position: "relative", flex: "1 1 250px" }}>
          <Search
            size={15}
            style={{ position: "absolute", left: 11, top: "50%", transform: "translateY(-50%)", color: "var(--muted)" }}
          />
          <input
            className="input"
            style={{ paddingLeft: "2.1rem" }}
            placeholder="Search Idli, Ghee Roast, Kothu Parotta, Pallipalayam, Biryani, Pizza..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <button
          type="button"
          className={`btn btn-sm ${onlySpecialty ? "btn-accent" : "btn-outline"}`}
          onClick={() => setOnlySpecialty((v) => !v)}
        >
          ★ Hotel Specials Only
        </button>
        <span className="badge badge-gray">{filtered.length} Dishes Shown</span>
      </div>

      {/* Category Pills */}
      <div
        style={{
          display: "flex",
          gap: "0.4rem",
          overflowX: "auto",
          paddingBottom: "0.5rem",
          marginBottom: "0.9rem",
        }}
      >
        <button
          type="button"
          className={`btn btn-sm ${selectedCategory === "ALL" ? "btn-primary" : "btn-outline"}`}
          style={{ whiteSpace: "nowrap" }}
          onClick={() => setSelectedCategory("ALL")}
        >
          All Categories ({items.length})
        </button>
        {derivedCategories.map((cat) => (
          <button
            key={cat}
            type="button"
            className={`btn btn-sm ${selectedCategory === cat ? "btn-primary" : "btn-outline"}`}
            style={{ whiteSpace: "nowrap" }}
            onClick={() => setSelectedCategory(cat)}
          >
            {cat}
          </button>
        ))}
      </div>

      {/* Dish Cards Grid */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, minmax(245px, 1fr))",
          gap: "0.95rem",
        }}
      >
        {filtered.map((item) => (
          <div
            key={`${item.category}-${item.id}`}
            className="card"
            style={{
              padding: 0,
              overflow: "hidden",
              opacity: item.is_available ? 1 : 0.65,
              display: "flex",
              flexDirection: "column",
            }}
          >
            <div style={{ position: "relative" }}>
              <img
                src={item.image_url || "/images/dishes/hero_virundhu.jpg"}
                alt={item.name}
                loading="lazy"
                style={{
                  width: "100%",
                  height: compactImage ? 120 : 145,
                  objectFit: "cover",
                  display: "block",
                }}
              />
              <span
                className="badge"
                style={{
                  position: "absolute",
                  top: 8,
                  left: 8,
                  background: "rgba(17, 40, 32, 0.85)",
                  color: "#fff",
                }}
              >
                {item.category}
              </span>
              {item.is_specialty && (
                <span
                  className="badge badge-amber"
                  style={{ position: "absolute", top: 8, right: 8 }}
                >
                  ★ Special
                </span>
              )}
            </div>

            <div style={{ padding: "0.85rem", display: "flex", flexDirection: "column", gap: "0.4rem", flex: 1 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 6 }}>
                <div style={{ fontWeight: 700, fontSize: "0.98rem" }}>
                  {item.emoji} {item.name}
                </div>
                <strong style={{ color: "var(--primary)", fontSize: "1.02rem", whiteSpace: "nowrap" }}>
                  ₹{item.price.toFixed(0)}
                </strong>
              </div>

              <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                <span className="badge badge-blue">~{item.dynamic_prep_minutes} mins</span>
                {!item.is_available && (
                  <span className="badge badge-red">{item.unavailable_reason || "Out of Stock"}</span>
                )}
              </div>

              <div
                style={{
                  fontSize: "0.78rem",
                  background: "#f0fdf4",
                  border: "1px solid #bbf7d0",
                  padding: "0.4rem 0.55rem",
                  borderRadius: 8,
                  color: "#166534",
                }}
              >
                <HeartPulse size={12} style={{ verticalAlign: "text-bottom", marginRight: 4 }} />
                {item.health_benefits}
              </div>

              {onSelectDish && (
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  style={{ marginTop: "auto" }}
                  disabled={!item.is_available}
                  onClick={() => onSelectDish(item)}
                >
                  <Plus size={14} /> {item.is_available ? actionLabel : "Out of Stock"}
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
