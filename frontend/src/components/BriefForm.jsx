import { useState } from "react";

import { api } from "../api.js";
import { isClubcard, isLep, isWhiteTile } from "../lib/spec.js";
import styles from "../styles.js";
import ComplianceMeter from "./ComplianceMeter.jsx";
import FormatPicker from "./FormatPicker.jsx";
import PaletteBar from "./PaletteBar.jsx";
import { Field, Pill, SectionLabel } from "./ui.jsx";

/**
 * The campaign brief. Every allow-list (tags, CTA wording, tiles, templates)
 * comes from GET /rules so the UI can never offer a non-compliant option.
 */
export default function BriefForm({
  form,
  setForm,
  spec,
  rules,
  formats,
  selectedFormats,
  setSelectedFormats,
  logo,
  copyContext,
  onError,
}) {
  const [suggesting, setSuggesting] = useState(false);
  const [suggestions, setSuggestions] = useState([]);

  const set = (name, value) => setForm((prev) => ({ ...prev, [name]: value }));
  const handleChange = (e) => set(e.target.name, e.target.value);
  const clubcard = isClubcard(form);
  const lep = isLep(form);

  const suggestCopy = async () => {
    setSuggesting(true);
    try {
      const res = await api.suggestHeadlines(copyContext?.category || "food", copyContext?.mood || undefined);
      setSuggestions(res.suggestions || []);
    } catch (e) {
      onError?.(e.message);
    } finally {
      setSuggesting(false);
    }
  };

  return (
    <div style={styles.formGrid}>
      {/* ── Content ── */}
      <div style={{ ...styles.sectionTitle, display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <span>Content</span>
        <button type="button" onClick={suggestCopy} disabled={suggesting} style={linkBtn}>
          {suggesting ? "Thinking…" : "Suggest compliant copy"}
        </button>
      </div>

      {suggestions.length > 0 && (
        <div style={{ ...styles.fullWidth, display: "flex", gap: "8px", flexWrap: "wrap" }}>
          {suggestions.map((s, i) => (
            <button
              key={i}
              type="button"
              onClick={() => {
                setForm((prev) => ({ ...prev, main_message: s.headline, sub_message: s.subhead }));
                setSuggestions([]);
              }}
              style={{
                textAlign: "left",
                background: "var(--surface)",
                border: "1px solid var(--border)",
                borderRadius: "8px",
                padding: "10px 12px",
                cursor: "pointer",
                flex: "1 1 180px",
              }}
            >
              <span style={{ display: "block", fontWeight: 700, fontSize: "13px" }}>{s.headline}</span>
              <span style={{ display: "block", fontSize: "12px", color: "var(--text-muted)" }}>{s.subhead}</span>
            </button>
          ))}
        </div>
      )}

      <Field label="Headline" style={styles.fullWidth}>
        <input id="input-main-message" name="main_message" placeholder="e.g. Taste the season" value={form.main_message} onChange={handleChange} style={styles.input} maxLength={60} />
      </Field>

      <Field label="Subhead" style={styles.fullWidth}>
        <input id="input-sub-message" name="sub_message" placeholder="e.g. Crafted with care" value={form.sub_message} onChange={handleChange} style={styles.input} maxLength={90} />
      </Field>

      <Field label="Template" hint={lep ? "white background, locked tag, no CTA" : undefined}>
        <select id="select-template" name="template" value={form.template} onChange={handleChange} style={styles.select}>
          {(rules?.templates || ["Standard", "LEP"]).map((t) => (
            <option key={t} value={t}>
              {t === "LEP" ? "Low Everyday Price (LEP)" : t}
            </option>
          ))}
        </select>
      </Field>

      <Field label="Call to action" hint={clubcard || lep ? "not permitted for this template" : "locked wording"}>
        <select
          id="select-cta"
          name="cta_text"
          value={clubcard || lep ? "" : form.cta_text}
          onChange={handleChange}
          disabled={clubcard || lep}
          style={{ ...styles.select, opacity: clubcard || lep ? 0.4 : 1 }}
        >
          <option value="">No CTA</option>
          {(rules?.cta_allowed_texts || []).map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </Field>

      {/* ── Retailer elements ── */}
      <div style={styles.sectionTitle}>Retailer elements</div>

      <Field label="Tesco tag" hint={lep ? "fixed for LEP" : undefined}>
        <select
          id="select-tesco-tag"
          name="tesco_tag"
          value={lep ? "Selected stores. While stocks last." : form.tesco_tag}
          onChange={handleChange}
          disabled={lep}
          style={styles.select}
        >
          <option value="">None</option>
          {(rules?.tesco_tags || []).map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </Field>

      <Field label="Value tile" hint="locked component">
        <select id="select-value-tile" name="value_tile_type" value={form.value_tile_type} onChange={handleChange} style={styles.select}>
          <option value="">None</option>
          {(rules?.value_tile_types || []).map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </Field>

      {clubcard && (
        <div style={{ ...styles.fullWidth, padding: "16px", background: "var(--surface)", borderRadius: "8px", border: "1px solid var(--border)" }}>
          <SectionLabel style={{ color: "#00539F" }}>Clubcard details</SectionLabel>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "16px" }}>
            <Field label="Clubcard price">
              <input id="input-clubcard-price" name="clubcard_price" placeholder="£3.50" value={form.clubcard_price} onChange={handleChange} style={styles.input} />
            </Field>
            <Field label="Regular price">
              <input id="input-regular-price" name="regular_price" placeholder="£5.00" value={form.regular_price} onChange={handleChange} style={styles.input} />
            </Field>
            <Field label="Ends (DD/MM)">
              <input id="input-clubcard-date" name="clubcard_date" placeholder="23/06" value={form.clubcard_date} onChange={handleChange} style={styles.input} />
            </Field>
          </div>
          <p style={{ fontSize: "12px", color: "var(--warning)", marginTop: "10px" }}>
            Disclaimer “{(rules?.clubcard_disclaimer || "Available in selected stores. Clubcard/app required. Ends {date}").replace("{date}", form.clubcard_date || "DD/MM")}” is added automatically. Flat tile, no CTA.
          </p>
        </div>
      )}

      {isWhiteTile(form) && (
        <Field label="White tile price" style={styles.fullWidth}>
          <input id="input-tile-price" name="value_tile_text" placeholder="£3.50" value={form.value_tile_text} onChange={handleChange} style={styles.input} />
        </Field>
      )}

      {/* ── Background ── */}
      <div style={styles.sectionTitle}>Background</div>

      <div style={{ ...styles.fullWidth, display: "flex", gap: "10px", flexWrap: "wrap" }}>
        {[
          { key: "auto", label: "AI / mood engine", hint: "Stable Diffusion when available, otherwise a palette-matched gradient" },
          { key: "solid", label: "Brand colour", hint: "A solid colour you choose or saved" },
        ].map((opt) => (
          <button
            key={opt.key}
            type="button"
            disabled={lep}
            onClick={() => set("background_mode", opt.key)}
            style={{
              flex: "1 1 200px",
              textAlign: "left",
              padding: "12px 14px",
              borderRadius: "8px",
              border: (lep ? "solid" : form.background_mode) === opt.key ? "1.5px solid var(--text-primary)" : "1px solid var(--border)",
              background: "var(--surface)",
              cursor: lep ? "not-allowed" : "pointer",
              opacity: lep ? 0.5 : 1,
            }}
          >
            <span style={{ display: "block", fontSize: "13px", fontWeight: 600 }}>{opt.label}</span>
            <span style={{ display: "block", fontSize: "11px", color: "var(--text-muted)" }}>{opt.hint}</span>
          </button>
        ))}
      </div>

      {(form.background_mode === "solid" || lep) && (
        <div style={{ ...styles.fullWidth, display: "flex", flexDirection: "column", gap: "12px" }}>
          <div style={styles.colorWrapper}>
            <input type="color" name="background_color" value={lep ? "#ffffff" : form.background_color} onChange={handleChange} disabled={lep} style={styles.colorInput} />
            <span style={styles.colorValue}>{lep ? "#FFFFFF (LEP)" : form.background_color}</span>
            {lep && <Pill tone="neutral">LEP requires white</Pill>}
          </div>
          {!lep && <PaletteBar currentColor={form.background_color} onPick={(hex) => set("background_color", hex)} logoFile={logo} onError={onError} />}
        </div>
      )}

      {/* ── Formats ── */}
      <div style={styles.sectionTitle}>Placements</div>
      <div style={styles.fullWidth}>
        <FormatPicker formats={formats} selected={selectedFormats} onChange={setSelectedFormats} />
      </div>

      <div style={{ ...styles.fullWidth, marginTop: "8px" }}>
        <ComplianceMeter spec={spec} onApplyFix={(field, text) => set(field === "headline" ? "main_message" : "sub_message", text)} />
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
  fontFamily: "var(--font-body)",
  fontStyle: "normal",
};
