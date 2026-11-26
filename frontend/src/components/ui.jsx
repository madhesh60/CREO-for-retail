/**
 * ui.jsx - small presentational primitives shared across pages.
 * Styling follows styles.js / index.css (warm light theme, Oswald + Inter).
 */

export function SectionLabel({ children, style }) {
  return (
    <p
      style={{
        fontSize: "11px",
        fontWeight: 700,
        textTransform: "uppercase",
        letterSpacing: "0.1em",
        color: "var(--text-muted)",
        marginBottom: "12px",
        ...style,
      }}
    >
      {children}
    </p>
  );
}

const TONES = {
  neutral: { bg: "var(--surface)", border: "var(--border)", text: "var(--text-secondary)" },
  info: { bg: "var(--info-bg)", border: "#BFDBFE", text: "var(--info-text)" },
  success: { bg: "rgba(16,185,129,0.10)", border: "#A7F3D0", text: "#047857" },
  warning: { bg: "var(--warning-bg)", border: "#FDE68A", text: "var(--warning)" },
  error: { bg: "var(--error-bg)", border: "#FECACA", text: "var(--error)" },
  brand: { bg: "rgba(0,83,159,0.07)", border: "#BFDBFE", text: "#00539F" },
};

export function Pill({ tone = "neutral", children, title, style }) {
  const t = TONES[tone] || TONES.neutral;
  return (
    <span
      title={title}
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: "6px",
        fontSize: "12px",
        padding: "4px 10px",
        borderRadius: "100px",
        background: t.bg,
        border: `1px solid ${t.border}`,
        color: t.text,
        whiteSpace: "nowrap",
        ...style,
      }}
    >
      {children}
    </span>
  );
}

export function Banner({ tone = "info", title, children, onClose, style }) {
  const t = TONES[tone] || TONES.info;
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      style={{
        padding: "14px 18px",
        background: t.bg,
        border: `1px solid ${t.border}`,
        borderRadius: "8px",
        color: t.text,
        fontSize: "13px",
        lineHeight: 1.6,
        position: "relative",
        ...style,
      }}
    >
      {title && (
        <p style={{ fontSize: "11px", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: "6px" }}>
          {title}
        </p>
      )}
      {children}
      {onClose && (
        <button
          type="button"
          onClick={onClose}
          aria-label="Dismiss"
          style={{
            position: "absolute",
            top: "8px",
            right: "10px",
            border: "none",
            background: "transparent",
            color: t.text,
            cursor: "pointer",
            fontSize: "16px",
            lineHeight: 1,
          }}
        >
          ×
        </button>
      )}
    </div>
  );
}

export function Button({ children, variant = "primary", loading = false, disabled, style, ...rest }) {
  const base = {
    fontFamily: "var(--font-display)",
    padding: "12px 20px",
    borderRadius: "100px",
    fontSize: "13px",
    fontWeight: 600,
    letterSpacing: "0.1em",
    textTransform: "uppercase",
    cursor: disabled || loading ? "not-allowed" : "pointer",
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "8px",
    transition: "opacity 0.15s, background 0.15s",
    opacity: disabled || loading ? 0.55 : 1,
    border: "1.5px solid var(--text-primary)",
    background: "var(--text-primary)",
    color: "#fff",
  };
  const variants = {
    primary: {},
    secondary: { background: "transparent", color: "var(--text-primary)" },
    ghost: { background: "transparent", border: "1.5px solid var(--border)", color: "var(--text-secondary)" },
    brand: { background: "#00539F", border: "1.5px solid #00539F" },
    danger: { background: "var(--error)", border: "1.5px solid var(--error)" },
  };
  return (
    <button type="button" disabled={disabled || loading} style={{ ...base, ...variants[variant], ...style }} {...rest}>
      {loading && <Spinner size={14} light={variant === "primary" || variant === "brand" || variant === "danger"} />}
      {children}
    </button>
  );
}

export function Spinner({ size = 18, light = false }) {
  return (
    <span
      className="spinner"
      style={{
        width: size,
        height: size,
        borderColor: light ? "rgba(255,255,255,0.35)" : "var(--border)",
        borderTopColor: light ? "#fff" : "var(--text-primary)",
      }}
    />
  );
}

export function Card({ children, style, ...rest }) {
  return (
    <div
      style={{
        background: "var(--surface)",
        border: "1px solid var(--border)",
        borderRadius: "12px",
        padding: "20px",
        ...style,
      }}
      {...rest}
    >
      {children}
    </div>
  );
}

export function Field({ label, hint, children, style }) {
  return (
    <div style={style}>
      <label
        style={{
          display: "block",
          fontSize: "12px",
          fontWeight: 600,
          color: "var(--text-secondary)",
          marginBottom: "6px",
        }}
      >
        {label}
        {hint && <span style={{ fontWeight: 400, color: "var(--text-muted)", marginLeft: "6px" }}>{hint}</span>}
      </label>
      {children}
    </div>
  );
}

export function ScoreRing({ value, label, size = 56, tone }) {
  const v = Math.max(0, Math.min(100, Number(value) || 0));
  const colour = tone || (v >= 85 ? "#047857" : v >= 70 ? "#00539F" : v >= 55 ? "#B45309" : "#B91C1C");
  return (
    <div style={{ display: "flex", alignItems: "center", gap: "10px" }} title={label}>
      <div
        style={{
          width: size,
          height: size,
          borderRadius: "50%",
          background: `conic-gradient(${colour} ${v * 3.6}deg, rgba(0,0,0,0.06) 0deg)`,
          display: "grid",
          placeItems: "center",
        }}
      >
        <div
          style={{
            width: size - 12,
            height: size - 12,
            borderRadius: "50%",
            background: "var(--surface)",
            display: "grid",
            placeItems: "center",
            fontWeight: 700,
            fontSize: size > 50 ? "15px" : "12px",
            color: colour,
          }}
        >
          {value == null ? "–" : v}
        </div>
      </div>
      {label && (
        <div style={{ fontSize: "12px", color: "var(--text-muted)", lineHeight: 1.3 }}>
          {label}
        </div>
      )}
    </div>
  );
}
