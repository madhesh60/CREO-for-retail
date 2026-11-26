import { useEffect, useState } from "react";

import { api } from "../api.js";
import { Card, Pill, SectionLabel } from "../components/ui.jsx";
import styles from "../styles.js";

const WORKFLOW = [
  { step: "1", title: "Bring assets", desc: "Upload up to three packshots and a logo. Backgrounds are removed with U²-Net (or a colour key), and the editor lets you crop, rotate and resize." },
  { step: "2", title: "Write the brief", desc: "Headline, subhead, locked CTA wording, Tesco tag and value tile. The live meter scores compliance as you type and offers rewrites. Or press Autopilot." },
  { step: "3", title: "Gate", desc: "Copy rules (Appendix B §2), structure, tiles, faces (W001) and a CNN alcohol classifier run before a single pixel is drawn." },
  { step: "4", title: "Compose", desc: "Every placement is laid out from scratch: safe zones, 20px minimum type, WCAG AA contrast with automatic text backing, flat Clubcard tiles, Drinkaware lock-up." },
  { step: "5", title: "Verify with CV", desc: "The rendered pixels are re-checked: safe-zone scan, template matching for tile and logo, percentile contrast, font sizes and lock-up legibility." },
  { step: "6", title: "Export", desc: "PNG and JPEG under 500 KB each, a design-quality score, an evidence-based compliance report and an optional campaign ZIP." },
];

// Plain-language fixes for each rule code (the authoritative rule text comes from the API).
const FIXES = {
  E001: "Alcohol products need the Drinkaware lock-up. Press 'Apply Drinkaware' to add it; it is placed in black or white, at least 20px tall, with WCAG AA contrast.",
  E002: "Remove the flagged word or accept the suggested rewrite. Prices and discounts belong only inside value tiles.",
  E003: "Headline, subhead, logo and packshot are all mandatory. Clubcard tiles also need a price and an Ends DD/MM date.",
  E004: "Value tiles are locked components: 'New' cannot be edited, the White tile needs a price, 'Clubcard' may only appear via the Clubcard tile.",
  E005: "Low Everyday Price creatives need a white background, the tag 'Selected stores. While stocks last.' and no CTA.",
  E006: "Shorten the copy or remove an element; on 9:16 stories the top 200px and bottom 250px must stay empty for the platform UI.",
  E007: "Every text element must be at least 20px on social formats. Use shorter copy so the layout can keep type large.",
  E008: "Text must reach 4.5:1 contrast. Pick a calmer background colour; the composer adds a backing strip automatically when it can.",
  E009: "Pick one of the approved tags from the dropdown. Free-text tags are never allowed.",
  E010: "This placement requires a Tesco tag. Choose one in the brief.",
  E011: "Keep the packshot closest to the CTA with the minimum gap for the format.",
  E012: "CTA wording is locked to the approved list, and no CTA is allowed on Clubcard or LEP creatives.",
  E013: "The product must fill at least 10% of the packshot. Crop closer with the image editor.",
  E014: "Nothing may overlap a value tile. Try fewer products or shorter copy.",
  E015: "Exports must stay under 500 KB. The exporter quantises and rescales automatically; this only fails on extreme images.",
  W001: "A person was detected. Confirm you hold the usage rights to continue; this is a warning, not a block.",
  W002: "The product sits far off-centre in the packshot. Re-crop for a stronger composition.",
};

export default function Docs() {
  const [rules, setRules] = useState(null);
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState(null);

  useEffect(() => {
    api.rules().then(setRules).catch(() => setRules(null));
  }, []);

  const codes = Object.entries(rules?.rule_sources || {}).map(([code, source]) => ({ code, source, fix: FIXES[code] || "" }));
  const filtered = codes.filter((c) => `${c.code} ${c.source} ${c.fix}`.toLowerCase().includes(search.toLowerCase()));

  return (
    <div style={{ maxWidth: 1100, margin: "0 auto", padding: "48px 40px" }}>
      <div style={{ marginBottom: 48 }}>
        <h1 style={{ fontFamily: "var(--font-display)", fontSize: 44, fontWeight: 700, letterSpacing: "0.04em", textTransform: "uppercase", marginBottom: 8 }}>Rule guide</h1>
        <p style={{ fontSize: 15, color: "var(--text-muted)" }}>
          How CREO turns the retailer guidelines (Appendix B) into checks, and what to do when something is blocked. Allow-lists below are read live from the API, so this page can never drift from the engine.
        </p>
      </div>

      <section style={{ marginBottom: 48 }}>
        <h2 style={h2}>Workflow</h2>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 16 }}>
          {WORKFLOW.map((s) => (
            <Card key={s.step}>
              <SectionLabel>Step {s.step}</SectionLabel>
              <h3 style={{ fontSize: 15, fontWeight: 700, margin: "0 0 8px" }}>{s.title}</h3>
              <p style={{ fontSize: 13, color: "var(--text-secondary)", margin: 0, lineHeight: 1.6 }}>{s.desc}</p>
            </Card>
          ))}
        </div>
      </section>

      {rules && (
        <section style={{ marginBottom: 48 }}>
          <h2 style={h2}>Locked components (live from the engine)</h2>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 16 }}>
            <Card>
              <SectionLabel>Tesco tags</SectionLabel>
              {rules.tesco_tags.map((t) => (
                <Pill key={t} tone="brand" style={{ margin: "0 6px 6px 0" }}>{t}</Pill>
              ))}
            </Card>
            <Card>
              <SectionLabel>CTA wording</SectionLabel>
              {rules.cta_allowed_texts.map((t) => (
                <Pill key={t} tone="neutral" style={{ margin: "0 6px 6px 0" }}>{t}</Pill>
              ))}
            </Card>
            <Card>
              <SectionLabel>Value tiles</SectionLabel>
              {rules.value_tile_types.map((t) => (
                <Pill key={t} tone="neutral" style={{ margin: "0 6px 6px 0" }}>{t}</Pill>
              ))}
            </Card>
            <Card>
              <SectionLabel>Thresholds</SectionLabel>
              <p style={{ fontSize: 13, color: "var(--text-secondary)", margin: 0, lineHeight: 1.8 }}>
                Contrast ≥ {rules.contrast_ratio}:1 · type ≥ {Object.values(rules.min_font_size_px)[0]}px · story safe zones {rules.safe_zones.instagram_story.top}/{rules.safe_zones.instagram_story.bottom}px · exports ≤ {rules.export_max_kb} KB
              </p>
            </Card>
          </div>
          <Card style={{ marginTop: 16 }}>
            <SectionLabel>Blocked vocabulary by category</SectionLabel>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 12 }}>
              {Object.entries(rules.forbidden_terms).map(([cat, terms]) => (
                <div key={cat}>
                  <strong style={{ fontSize: 12, textTransform: "uppercase", letterSpacing: "0.06em", color: "var(--text-muted)" }}>{rules.forbidden_category_labels?.[cat] || cat}</strong>
                  <p style={{ fontSize: 12, color: "var(--text-secondary)", margin: "4px 0 0", lineHeight: 1.6 }}>{terms.join(", ")}</p>
                </div>
              ))}
            </div>
            <p style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 12 }}>
              Matching is whole-word and phrase based, and product descriptors such as “sugar free” or “green tea” are recognised as safe, so everyday copy is not blocked by accident.
            </p>
          </Card>
        </section>
      )}

      <section>
        <h2 style={h2}>Error and fix library</h2>
        <input
          id="docs-search"
          type="text"
          placeholder="Search by code (E004) or keyword (Clubcard)…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ ...styles.input, marginBottom: 20 }}
        />
        <div style={{ display: "grid", gap: 8 }}>
          {filtered.length === 0 && <p style={{ color: "var(--text-muted)", fontSize: 14 }}>{rules ? "No results." : "Connecting to the API…"}</p>}
          {filtered.map((item) => (
            <button
              key={item.code}
              type="button"
              onClick={() => setSelected(item)}
              style={{ display: "flex", alignItems: "center", gap: 16, padding: "12px 16px", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 8, cursor: "pointer", textAlign: "left" }}
            >
              <code style={{ fontWeight: 700, color: item.code.startsWith("W") ? "var(--warning)" : "var(--error)", fontSize: 12, background: item.code.startsWith("W") ? "var(--warning-bg)" : "var(--error-bg)", padding: "4px 8px", borderRadius: 4 }}>
                {item.code}
              </code>
              <span style={{ flex: 1 }}>
                <span style={{ display: "block", fontWeight: 600, fontSize: 14 }}>{item.source}</span>
                <span style={{ display: "block", fontSize: 12, color: "var(--text-muted)" }}>{item.fix.slice(0, 110)}{item.fix.length > 110 ? "…" : ""}</span>
              </span>
              <span style={{ color: "var(--text-muted)" }}>›</span>
            </button>
          ))}
        </div>
      </section>

      {selected && (
        <div onClick={() => setSelected(null)} style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.4)", display: "grid", placeItems: "center", zIndex: 9999 }}>
          <div onClick={(e) => e.stopPropagation()} style={{ background: "#fff", width: 560, maxWidth: "90vw", borderRadius: 12, padding: 32, border: "1px solid var(--border)" }}>
            <code style={{ fontWeight: 700, color: "var(--error)", fontSize: 12, background: "var(--error-bg)", padding: "4px 10px", borderRadius: 4 }}>{selected.code}</code>
            <h2 style={{ margin: "14px 0 6px", fontSize: 22, fontWeight: 800 }}>{selected.source}</h2>
            <div style={{ background: "var(--info-bg)", padding: 16, borderRadius: 8, borderLeft: "3px solid var(--info-text)", marginTop: 16 }}>
              <SectionLabel style={{ color: "var(--info-text)", marginBottom: 6 }}>How to fix</SectionLabel>
              <p style={{ margin: 0, fontSize: 14, lineHeight: 1.6 }}>{selected.fix}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

const h2 = { fontFamily: "var(--font-heading)", fontSize: 22, fontWeight: 600, fontStyle: "italic", marginBottom: 20, paddingBottom: 12, borderBottom: "1px solid var(--border)" };
