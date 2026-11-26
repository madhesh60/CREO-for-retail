import { useRef, useState } from "react";

import { api } from "../api.js";
import { useObjectUrl, useObjectUrls } from "../hooks/useObjectUrl.js";
import styles from "../styles.js";
import { Pill, SectionLabel } from "./ui.jsx";

const ACCEPT = "image/png,image/jpeg,image/webp";

function DropZone({ title, subtitle, multiple, onFiles, id }) {
  const input = useRef(null);
  const [over, setOver] = useState(false);
  const handle = (files) => {
    const list = Array.from(files || []).filter((f) => f.type.startsWith("image/"));
    if (list.length) onFiles(list);
  };
  return (
    <div
      id={id}
      role="button"
      tabIndex={0}
      onClick={() => input.current?.click()}
      onKeyDown={(e) => e.key === "Enter" && input.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        handle(e.dataTransfer.files);
      }}
      style={{
        ...styles.uploadZone,
        flex: "1 1 180px",
        borderColor: over ? "var(--text-primary)" : "var(--border-dark)",
        background: over ? "var(--bg)" : "var(--surface)",
      }}
    >
      <p style={styles.uploadZoneTitle}>{title}</p>
      <p style={styles.uploadZoneSubtitle}>{subtitle}</p>
      <input
        ref={input}
        type="file"
        accept={ACCEPT}
        multiple={multiple}
        style={{ display: "none" }}
        onChange={(e) => {
          handle(e.target.files);
          e.target.value = "";
        }}
      />
    </div>
  );
}

function Thumb({ file, url, label, onRemove, onEdit }) {
  return (
    <div style={styles.previewCard}>
      <span style={styles.previewBadge}>{label}</span>
      {url && <img src={url} style={styles.previewThumb} alt={label} />}
      <button type="button" style={styles.removeBtn} onClick={onRemove} aria-label={`Remove ${label}`}>
        ×
      </button>
      <button
        type="button"
        title="Edit image (crop, rotate, resize, remove background)"
        onClick={() => onEdit(file)}
        style={{ ...styles.removeBtn, top: "auto", bottom: "6px", fontSize: "10px" }}
      >
        ✎
      </button>
    </div>
  );
}

/**
 * Left column: packshots (up to 3) + logo, with drag & drop, inline editing
 * and an optional classical-CV quality read-out for the primary packshot.
 */
export default function AssetPanel({ products, setProducts, logo, setLogo, onEdit, alcoholHint, onError }) {
  const productUrls = useObjectUrls(products);
  const logoUrl = useObjectUrl(logo);
  const [analysis, setAnalysis] = useState(null);
  const [analysing, setAnalysing] = useState(false);

  const analyse = async () => {
    if (!products[0]) return;
    setAnalysing(true);
    try {
      setAnalysis(await api.cvAnalyze(products[0]));
    } catch (e) {
      onError?.(e.message);
    } finally {
      setAnalysing(false);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
      <div>
        <SectionLabel>Assets</SectionLabel>
        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap" }}>
          <DropZone
            id="upload-products"
            title="Product packshot"
            subtitle="Drop up to 3 images · PNG, JPG, WEBP"
            multiple
            onFiles={(files) => setProducts((prev) => [...prev, ...files].slice(0, 3))}
          />
          <DropZone id="upload-logo" title="Brand logo" subtitle="Single image, transparent PNG ideal" onFiles={(files) => setLogo(files[0])} />
        </div>
      </div>

      {products.length === 0 && !logo ? (
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            border: "1.5px dashed var(--border)",
            borderRadius: "8px",
            padding: "48px 20px",
            minHeight: "220px",
            color: "var(--text-muted)",
            background: "var(--surface)",
            textAlign: "center",
          }}
        >
          <p style={{ fontSize: "13px", fontWeight: 500 }}>No assets yet</p>
          <p style={{ fontSize: "12px", marginTop: "4px" }}>Backgrounds are removed automatically; the editor lets you crop, rotate and resize.</p>
        </div>
      ) : (
        <div style={styles.previewSection}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <SectionLabel style={{ marginBottom: 0 }}>Preview</SectionLabel>
            {products[0] && (
              <button type="button" onClick={analyse} disabled={analysing} style={linkBtn}>
                {analysing ? "Analysing…" : "Analyse packshot"}
              </button>
            )}
          </div>
          <div style={styles.previewGrid}>
            {products.map((prod, idx) => (
              <Thumb
                key={`${prod.name}-${idx}`}
                file={prod}
                url={productUrls[idx]}
                label={`Pack ${idx + 1}`}
                onRemove={() => setProducts((prev) => prev.filter((_, i) => i !== idx))}
                onEdit={() => onEdit("product", idx, prod)}
              />
            ))}
            {logo && <Thumb file={logo} url={logoUrl} label="Logo" onRemove={() => setLogo(null)} onEdit={() => onEdit("logo", -1, logo)} />}
          </div>
        </div>
      )}

      {analysis && (
        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <Pill tone="brand">Quality {analysis.quality?.score}/100</Pill>
          <Pill tone={analysis.quality?.sharp ? "success" : "warning"}>{analysis.quality?.sharp ? "Sharp" : "Soft focus"}</Pill>
          <Pill tone="neutral">Exposure {analysis.quality?.exposure}</Pill>
          <Pill tone="neutral">Harmony {analysis.palette_harmony?.scheme}</Pill>
          <Pill tone={analysis.faces?.count ? "warning" : "success"}>
            {analysis.faces?.count ? `${analysis.faces.count} face(s) detected` : "No people detected"}
          </Pill>
          {analysis.text_regions?.has_text && <Pill tone="warning">Text detected in image</Pill>}
          {(analysis.dominant_colors || []).slice(0, 4).map((rgb, i) => (
            <span
              key={i}
              title={`rgb(${rgb.join(",")})`}
              style={{ width: 22, height: 22, borderRadius: "50%", background: `rgb(${rgb.join(",")})`, border: "1px solid var(--border-dark)" }}
            />
          ))}
        </div>
      )}

      {alcoholHint && (
        <div style={{ padding: "12px 16px", background: "var(--warning-bg)", border: "1px solid #FDE68A", borderRadius: "6px", fontSize: "13px", color: "var(--warning)" }}>
          Alcohol keywords detected in your copy. The Drinkaware lock-up will be added automatically.
        </div>
      )}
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
