/**
 * Choose which Facebook / Instagram placements to render. Each format is
 * re-laid-out by the composer, so the preview ratio hints at the layout.
 */
export default function FormatPicker({ formats = [], selected = [], onChange }) {
  const toggle = (key) => {
    const next = selected.includes(key) ? selected.filter((k) => k !== key) : [...selected, key];
    onChange(next.length ? next : [key]); // never allow zero formats
  };

  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))", gap: "10px" }}>
      {formats.map((f) => {
        const active = selected.includes(f.key);
        const ratio = f.width / f.height;
        return (
          <button
            key={f.key}
            type="button"
            onClick={() => toggle(f.key)}
            title={(f.channels || []).join(", ")}
            style={{
              textAlign: "left",
              padding: "10px",
              borderRadius: "8px",
              border: active ? "1.5px solid var(--text-primary)" : "1px solid var(--border)",
              background: active ? "var(--surface)" : "transparent",
              cursor: "pointer",
              display: "flex",
              gap: "10px",
              alignItems: "center",
              opacity: active ? 1 : 0.7,
            }}
          >
            <span
              aria-hidden
              style={{
                width: ratio >= 1 ? 34 : Math.round(34 * ratio),
                height: ratio >= 1 ? Math.round(34 / ratio) : 34,
                background: active ? "var(--text-primary)" : "var(--border-dark)",
                borderRadius: 3,
                flexShrink: 0,
              }}
            />
            <span>
              <span style={{ display: "block", fontSize: "12px", fontWeight: 600, color: "var(--text-primary)" }}>{f.label}</span>
              <span style={{ display: "block", fontSize: "11px", color: "var(--text-muted)" }}>
                {f.width}×{f.height} · {f.ratio}
              </span>
            </span>
          </button>
        );
      })}
    </div>
  );
}
