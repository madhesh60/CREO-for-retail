import { useState, useEffect, useRef } from "react";
import { checkCompliance } from "./api";

/**
 * Live compliance meter.
 * Debounces the spec and hits /compliance-check so the user sees a 0-100 score
 * (green = safe, amber = warning, red = blocked) update as they type — before
 * they ever hit Generate.
 */
export default function ComplianceMeter({ spec }) {
  const [result, setResult] = useState(null);
  const timer = useRef(null);

  useEffect(() => {
    // Only bother once there's some copy to check.
    if (!spec || (!spec.main_message && !spec.sub_message)) {
      setResult(null);
      return;
    }
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      try {
        setResult(await checkCompliance(spec));
      } catch {
        /* network hiccup — silently ignore, meter just won't update */
      }
    }, 450);
    return () => clearTimeout(timer.current);
  }, [spec?.main_message, spec?.sub_message, spec?.cta_text,
      spec?.value_tile_type, spec?.tesco_tag, spec?.clubcard_date, spec?.clubcard_price]);

  if (!result) return null;

  const COLORS = {
    safe: { bar: "#10B981", bg: "rgba(16,185,129,0.10)", border: "#A7F3D0", text: "#047857", label: "Compliant" },
    warning: { bar: "#F59E0B", bg: "rgba(245,158,11,0.10)", border: "#FDE68A", text: "#B45309", label: "Needs confirmation" },
    blocked: { bar: "#DC2626", bg: "rgba(220,38,38,0.08)", border: "#FECACA", text: "#B91C1C", label: "Blocked" },
    error: { bar: "#9CA3AF", bg: "rgba(156,163,175,0.10)", border: "#E5E7EB", text: "#6B7280", label: "Unavailable" },
  };
  const c = COLORS[result.status] || COLORS.error;

  return (
    <div style={{ padding: "14px 16px", background: c.bg, border: `1px solid ${c.border}`, borderRadius: "8px", marginBottom: "16px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
        <span style={{ fontSize: "11px", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: c.text }}>
          Compliance Score — {c.label}
        </span>
        <strong style={{ fontSize: "16px", color: c.text }}>{result.score}/100</strong>
      </div>
      <div style={{ height: "8px", borderRadius: "100px", background: "rgba(0,0,0,0.06)", overflow: "hidden" }}>
        <div style={{ width: `${result.score}%`, height: "100%", background: c.bar, transition: "width 0.3s ease" }} />
      </div>
      {(result.errors?.length > 0 || result.warnings?.length > 0) && (
        <ul style={{ margin: "10px 0 0", paddingLeft: "18px", fontSize: "12px", color: c.text }}>
          {result.errors?.slice(0, 4).map((e, i) => <li key={`e${i}`}>{e}</li>)}
          {result.warnings?.slice(0, 2).map((w, i) => <li key={`w${i}`} style={{ opacity: 0.85 }}>{w}</li>)}
        </ul>
      )}
    </div>
  );
}
