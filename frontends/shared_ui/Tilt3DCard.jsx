import { useRef, useState } from "react";

/**
 * Interactive 3D gesture tilt card supporting both laptop mouse hover and mobile touch gestures.
 */
export default function Tilt3DCard({ children, className = "", style = {}, maxTilt = 9 }) {
  const cardRef = useRef(null);
  const [transform, setTransform] = useState("rotateX(0deg) rotateY(0deg) scale3d(1,1,1)");
  const [glare, setGlare] = useState("radial-gradient(circle at 50% 50%, rgba(255,255,255,0.28), transparent 60%)");

  function updateTilt(clientX, clientY) {
    const el = cardRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const x = (clientX - rect.left) / rect.width;
    const y = (clientY - rect.top) / rect.height;
    const rx = ((0.5 - y) * 2 * maxTilt).toFixed(2);
    const ry = ((x - 0.5) * 2 * maxTilt).toFixed(2);
    setTransform(`rotateX(${rx}deg) rotateY(${ry}deg) scale3d(1.02, 1.02, 1.02)`);
    setGlare(
      `radial-gradient(circle at ${(x * 100).toFixed(1)}% ${(y * 100).toFixed(1)}%, rgba(255,255,255,0.34), transparent 62%)`
    );
  }

  function resetTilt() {
    setTransform("rotateX(0deg) rotateY(0deg) scale3d(1,1,1)");
  }

  return (
    <div className="tilt3d-wrapper">
      <div
        ref={cardRef}
        className={`tilt3d-card ${className}`}
        style={{ ...style, transform }}
        onMouseMove={(e) => updateTilt(e.clientX, e.clientY)}
        onMouseLeave={resetTilt}
        onTouchMove={(e) => {
          if (e.touches && e.touches[0]) {
            updateTilt(e.touches[0].clientX, e.touches[0].clientY);
          }
        }}
        onTouchEnd={resetTilt}
      >
        <div className="tilt3d-glare" style={{ background: glare }} />
        {children}
      </div>
    </div>
  );
}
