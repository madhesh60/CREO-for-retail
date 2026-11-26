import { dataUrl } from "../lib/spec.js";
import styles from "../styles.js";
import { Button, Card, Pill, ScoreRing, SectionLabel } from "./ui.jsx";

/**
 * Three alternative creative sets from one brief. Each used a different
 * background treatment and passed the same compliance pipeline.
 */
export default function VariationsGrid({ variations, onUse }) {
  if (!variations?.length) return null;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
      <SectionLabel style={{ marginBottom: 0 }}>Suggested variations · same brief, same rules, different treatment</SectionLabel>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "16px" }}>
        {variations.map((variant) => {
          const creatives = variant.creatives || {};
          const firstKey = Object.keys(creatives).find((k) => k !== "validation" && creatives[k]?.png);
          const first = firstKey ? creatives[firstKey] : null;
          const v = creatives.validation || {};
          return (
            <Card key={variant.variation_index} style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: "13px", fontWeight: 700 }}>{variant.style?.name || `Variation ${variant.variation_index + 1}`}</span>
                {variant.design_score != null && <ScoreRing value={variant.design_score} size={40} />}
              </div>
              {first ? (
                <img src={dataUrl(first.png)} style={{ ...styles.image, aspectRatio: `${first.width} / ${first.height}`, objectFit: "cover" }} alt={variant.style?.name || "variation"} />
              ) : (
                <div style={{ aspectRatio: "1", background: "var(--border)", borderRadius: "6px", display: "grid", placeItems: "center", color: "var(--text-muted)", fontSize: "12px" }}>
                  Withheld by compliance
                </div>
              )}
              <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                <Pill tone={v.valid ? "success" : "error"}>{v.valid ? `${(v.exported_formats || []).length} formats` : "Blocked"}</Pill>
                {variant.style?.gradient_type && <Pill tone="neutral">{variant.style.gradient_type.replace("_", " ")}</Pill>}
                <Pill tone="neutral">seed {variant.seed}</Pill>
              </div>
              <Button variant="secondary" onClick={() => onUse(creatives)} style={{ padding: "8px 14px", fontSize: "12px" }}>
                Use this variation
              </Button>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
