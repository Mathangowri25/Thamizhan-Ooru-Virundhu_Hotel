import { Users } from "lucide-react";

export default function FloorPlanGrid({ tables, selectedTableId, onSelectTable }) {
  return (
    <div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: "0.75rem",
          flexWrap: "wrap",
          gap: "0.5rem",
        }}
      >
        <div style={{ fontSize: "0.86rem", color: "var(--muted)" }}>
          <strong>7 Tables Total:</strong> 6 Small Round Tables (up to 5 chairs) &amp; 1 Large Table (up to 10 members)
        </div>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <span className="badge badge-green">● Green: Available</span>
          <span className="badge badge-red">● Red: Already Booked</span>
        </div>
      </div>

      <div className="floor-plan">
        {tables.map((t) => {
          const isBooked = t.status === "BOOKED";
          const isSelected = selectedTableId === t.id;
          return (
            <div
              key={t.id}
              onClick={() => {
                if (!isBooked && onSelectTable) onSelectTable(t);
              }}
              className={`table-node ${t.shape} ${isBooked ? "booked" : "available"} ${
                isSelected ? "selected" : ""
              }`}
              title={isBooked ? "Already Booked for selected slot" : `Select ${t.table_code}`}
            >
              <div style={{ fontWeight: 800, fontSize: "1.05rem" }}>{t.table_code}</div>
              <div style={{ fontSize: "0.78rem", color: "var(--muted)", marginBottom: "0.3rem" }}>
                {t.shape === "large" ? "Large Banquet" : "Small Round"}
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: "0.8rem", fontWeight: 600 }}>
                <Users size={14} /> Up to {t.capacity}
              </div>
              <div style={{ marginTop: "0.45rem" }}>
                <span className={`badge ${isBooked ? "badge-red" : "badge-green"}`}>
                  {isBooked ? "Already Booked" : "Available"}
                </span>
              </div>
              {isBooked && t.booked_by && (
                <div style={{ fontSize: "0.72rem", color: "#991b1b", marginTop: 4 }}>
                  Reserved ({t.booked_by.split(" ")[0]})
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
