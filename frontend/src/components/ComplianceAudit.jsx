import { Pill } from "./ui.jsx";

/**
 * Evidence table for one rendered format: every rule the CV layer checked,
 * what it measured, and the threshold it was held to.
 */
export default function ComplianceAudit({ checks = [], errors = [] }) {
  if (!checks.length && !errors.length) return null;
  return (
    <div style={{ marginTop: "12px" }}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "12px" }}>
        <thead>
          <tr style={{ textAlign: "left", color: "var(--text-muted)" }}>
            <th style={th}>Rule</th>
            <th style={th}>Measured</th>
            <th style={th}>Threshold</th>
            <th style={{ ...th, textAlign: "right" }}>Result</th>
          </tr>
        </thead>
        <tbody>
          {checks.map((c, i) => (
            <tr key={`${c.code}-${i}`} style={{ borderTop: "1px solid var(--border)" }}>
              <td style={td}>
                <div style={{ fontWeight: 600, color: "var(--text-primary)" }}>{c.rule}</div>
                <div style={{ color: "var(--text-muted)", fontSize: "11px" }}>
                  <code>{c.code}</code> · {c.source}
                </div>
              </td>
              <td style={{ ...td, color: "var(--text-secondary)" }}>{String(c.measured ?? "–")}</td>
              <td style={{ ...td, color: "var(--text-muted)" }}>{String(c.threshold ?? "–")}</td>
              <td style={{ ...td, textAlign: "right" }}>
                <Pill tone={c.pass ? "success" : "error"}>{c.pass ? "Pass" : "Fail"}</Pill>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {errors.length > 0 && (
        <ul style={{ margin: "10px 0 0", paddingLeft: "18px", color: "var(--error)", fontSize: "12px", lineHeight: 1.6 }}>
          {errors.map((e, i) => (
            <li key={i}>{e}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

const th = { padding: "6px 8px", fontWeight: 600, fontSize: "11px", textTransform: "uppercase", letterSpacing: "0.06em" };
const td = { padding: "8px", verticalAlign: "top" };
