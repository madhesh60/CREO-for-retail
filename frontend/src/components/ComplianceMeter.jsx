import { useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import { splitErrorCode } from "../lib/spec.js";

const COLORS = {
  safe: { bar: "#10B981", bg: "rgba(16,185,129,0.10)", border: "#A7F3D0", text: "#047857", label: "Compliant" },
  warning: { bar: "#F59E0B", bg: "rgba(245,158,11,0.10)", border: "#FDE68A", text: "#B45309", label: "Needs confirmation" },
  blocked: { bar: "#DC2626", bg: "rgba(220,38,38,0.08)", border: "#FECACA", text: "#B91C1C", label: "Blocked" },
  error: { bar: "#9CA3AF", bg: "rgba(156,163,175,0.10)", border: "#E5E7EB", text: "#6B7280", label: "Unavailable" },
};

/**
 * Live compliance meter. Debounces the spec and asks the backend for a 0-100
 * score, per-field issues and auto-fix suggestions as the user types.
 */
export default function ComplianceMeter({ spec, onApplyFix }) {
  const [result, setResult] = useState(null);
  const timer = useRef(null);
  const hasCopy = Boolean(spec?.main_message || spec?.sub_message);
  const key = JSON.stringify(spec || {});

  useEffect(() => {
    if (!hasCopy) return undefined;
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      api
        .complianceCheck(JSON.parse(key))
        .then(setResult)
        .catch(() => setResult({ status: "error", score: 0, errors: [], warnings: [], fixes: {} }));
    }, 400);
    return () => clearTimeout(timer.current);
  }, [key, hasCopy]);

  if (!hasCopy || !result) return null;

  const c = COLORS[result.status] || COLORS.error;
  const fixes = result.fixes || {};

  return (
    <div style={{ padding: "14px 16px", background: c.bg, border: `1px solid ${c.border}`, borderRadius: "8px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
        <span style={{ fontSize: "11px", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: c.text }}>
          Live compliance · {c.label}
        </span>
        <strong style={{ fontSize: "16px", color: c.text }}>{result.score}/100</strong>
      </div>
      <div style={{ height: "8px", borderRadius: "100px", background: "rgba(0,0,0,0.06)", overflow: "hidden" }}>
        <div style={{ width: `${result.score}%`, height: "100%", background: c.bar, transition: "width 0.3s ease" }} />
      </div>

      {result.errors?.length > 0 && (
        <ul style={{ margin: "10px 0 0", paddingLeft: "18px", fontSize: "12px", color: c.text, lineHeight: 1.6 }}>
          {result.errors.slice(0, 5).map((e, i) => {
            const { code, message } = splitErrorCode(e);
            return (
              <li key={`e${i}`}>
                {code && <code style={{ fontSize: "11px", marginRight: "6px", opacity: 0.8 }}>{code}</code>}
                {message}
              </li>
            );
          })}
        </ul>
      )}

      {onApplyFix &&
        Object.entries(fixes).map(([field, fix]) =>
          fix?.rewritten && fix.rewritten !== fix.original ? (
            <div key={field} style={{ marginTop: "10px", display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap" }}>
              <span style={{ fontSize: "12px", color: c.text }}>
                Suggested {field}: <em>“{fix.rewritten}”</em>
              </span>
              <button
                type="button"
                onClick={() => onApplyFix(field, fix.rewritten)}
                style={{
                  fontSize: "11px",
                  fontWeight: 700,
                  textTransform: "uppercase",
                  letterSpacing: "0.06em",
                  border: `1px solid ${c.text}`,
                  color: c.text,
                  background: "transparent",
                  borderRadius: "100px",
                  padding: "4px 10px",
                  cursor: "pointer",
                }}
              >
                Apply fix
              </button>
            </div>
          ) : null,
        )}
    </div>
  );
}
