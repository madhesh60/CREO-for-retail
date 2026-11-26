import { useState } from "react";

import { api } from "../api.js";
import { useAuth } from "../auth/useAuth.js";
import { Pill } from "./ui.jsx";

/**
 * Brand palette: saved colours (per account), one-click apply, remove, and
 * "extract from logo" which clusters the logo's dominant colours.
 */
export default function PaletteBar({ currentColor, onPick, logoFile, onError }) {
  const { user, addColor, removeColor } = useAuth();
  const [extracted, setExtracted] = useState([]);
  const [busy, setBusy] = useState(false);

  const saved = user?.colors || [];

  const extract = async () => {
    if (!logoFile) return;
    setBusy(true);
    try {
      const res = await api.extractPalette(logoFile, 5);
      setExtracted(res.colors.map((c) => c.hex));
    } catch (e) {
      onError?.(e.message);
    } finally {
      setBusy(false);
    }
  };

  const Swatch = ({ hex, removable }) => (
    <span style={{ position: "relative", display: "inline-block" }}>
      <button
        type="button"
        title={hex}
        onClick={() => onPick(hex)}
        style={{
          width: 26,
          height: 26,
          borderRadius: "50%",
          background: hex,
          border: hex.toLowerCase() === (currentColor || "").toLowerCase() ? "2px solid var(--text-primary)" : "1px solid var(--border-dark)",
          cursor: "pointer",
        }}
      />
      {removable && (
        <button
          type="button"
          aria-label={`Remove ${hex}`}
          onClick={(e) => {
            e.stopPropagation();
            removeColor(hex).catch((err) => onError?.(err.message));
          }}
          style={{
            position: "absolute",
            top: -6,
            right: -6,
            width: 14,
            height: 14,
            borderRadius: "50%",
            border: "none",
            background: "#111",
            color: "#fff",
            fontSize: "9px",
            lineHeight: "14px",
            cursor: "pointer",
            padding: 0,
          }}
        >
          ×
        </button>
      )}
    </span>
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
      <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
        <span style={{ fontSize: "12px", color: "var(--text-muted)", minWidth: 90 }}>Saved colours</span>
        {saved.length === 0 && (
          <span style={{ fontSize: "12px", color: "var(--text-muted)" }}>
            {user ? "None yet." : "Sign in to store your brand palette."}
          </span>
        )}
        {saved.map((hex) => (
          <Swatch key={hex} hex={hex} removable />
        ))}
        {user && currentColor && !saved.includes(currentColor.toLowerCase()) && (
          <button
            type="button"
            onClick={() => addColor(currentColor).catch((err) => onError?.(err.message))}
            style={linkBtn}
          >
            + Save {currentColor}
          </button>
        )}
      </div>
      <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
        <span style={{ fontSize: "12px", color: "var(--text-muted)", minWidth: 90 }}>From logo</span>
        {extracted.map((hex) => (
          <Swatch key={hex} hex={hex} />
        ))}
        <button type="button" onClick={extract} disabled={!logoFile || busy} style={{ ...linkBtn, opacity: logoFile ? 1 : 0.5 }}>
          {busy ? "Extracting…" : extracted.length ? "Re-extract" : "Extract brand colours"}
        </button>
        {extracted.length > 0 && <Pill tone="brand">KMeans palette</Pill>}
      </div>
    </div>
  );
}

const linkBtn = {
  background: "none",
  border: "none",
  cursor: "pointer",
  fontSize: "12px",
  fontWeight: 600,
  color: "var(--text-primary)",
  textDecoration: "underline",
  padding: 0,
};
