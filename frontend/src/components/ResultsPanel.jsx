import { useState } from "react";

import { dataUrl, formatKb, labelize, splitErrorCode } from "../lib/spec.js";
import styles from "../styles.js";
import ComplianceAudit from "./ComplianceAudit.jsx";
import { Banner, Button, Card, Pill, ScoreRing, SectionLabel } from "./ui.jsx";

function FormatCard({ fmt, data, meta }) {
  const [showAudit, setShowAudit] = useState(false);
  const compliance = meta || {};
  const image = data?.png || data?.jpg;
  const design = data?.design || compliance.design;

  return (
    <Card style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "10px" }}>
        <div>
          <p style={{ ...styles.cardTitle, marginBottom: "2px" }}>{labelize(fmt)}</p>
          {data?.width && (
            <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>
              {data.width}×{data.height}
            </span>
          )}
        </div>
        {design?.design_score != null && <ScoreRing value={design.design_score} label={design.verdict} size={48} />}
      </div>

      {image ? (
        <img src={dataUrl(image)} style={styles.image} alt={`${fmt} creative`} loading="lazy" />
      ) : (
        <Banner tone="error" title="Withheld">
          {(data?.compliance_errors || [data?.error]).filter(Boolean).map((e, i) => (
            <div key={i}>{splitErrorCode(e).message}</div>
          ))}
        </Banner>
      )}

      <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center" }}>
        {data?.png && (
          <a href={dataUrl(data.png)} download={`creo_${fmt}.png`} style={dl}>
            PNG {formatKb(data.sizes_kb?.png)}
          </a>
        )}
        {data?.jpg && (
          <a href={dataUrl(data.jpg, "image/jpeg")} download={`creo_${fmt}.jpg`} style={dl}>
            JPG {formatKb(data.sizes_kb?.jpg)}
          </a>
        )}
        {compliance.checks?.length > 0 && (
          <button type="button" onClick={() => setShowAudit((v) => !v)} style={{ ...dl, background: "transparent", cursor: "pointer" }}>
            {showAudit ? "Hide" : "Show"} audit ({compliance.checks.filter((c) => c.pass).length}/{compliance.checks.length} pass)
          </button>
        )}
      </div>

      {showAudit && <ComplianceAudit checks={compliance.checks} errors={compliance.errors} />}
    </Card>
  );
}

/**
 * Everything the pipeline returned: validation verdict, intelligence read-outs,
 * confirmation prompts, per-format creatives with downloads and audit trails.
 */
export default function ResultsPanel({ results, autopilot, onConfirmPeople, onConfirmDrinkaware, onDownloadPack, downloading, savedBatchId, navigate }) {
  if (!results) return null;
  const v = results.validation || {};
  const formats = Object.entries(results).filter(([k]) => !["validation", "autopilot", "spec"].includes(k));
  const exported = formats.filter(([, d]) => d?.png);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
      {autopilot && (
        <Banner tone="brand" title="Autopilot brief">
          Classified as <strong>{autopilot.category}</strong> ({autopilot.confidence}%), mood <strong>{autopilot.mood}</strong>. Headline “{autopilot.headline}” · “{autopilot.subhead}” · tag “{autopilot.tesco_tag}”.
          {autopilot.drinkaware_applied && " Drinkaware lock-up applied automatically."}
        </Banner>
      )}

      {/* ── Verdict strip ── */}
      <Card style={{ display: "flex", gap: "20px", alignItems: "center", flexWrap: "wrap" }}>
        <Pill tone={v.valid ? "success" : "error"} style={{ fontSize: "13px", padding: "6px 14px" }}>
          {v.valid ? "Compliant" : "Blocked"}
        </Pill>
        {v.design_score != null && <ScoreRing value={v.design_score} label={"Design score\n(balance · space · hierarchy · harmony · legibility)"} />}
        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", flex: 1 }}>
          {v.mood && <Pill tone="brand">Mood: {v.mood}</Pill>}
          {v.category && v.category !== "unknown" && (
            <Pill tone="info" title={JSON.stringify(v.all_scores)}>
              CNN: {v.category} {v.confidence}%
            </Pill>
          )}
          {v.background_source && <Pill tone="neutral">Background: {labelize(v.background_source)}</Pill>}
          {v.bg_attempts && <Pill tone="neutral">SD attempts: {v.bg_attempts}</Pill>}
          {v.is_alcohol && <Pill tone="warning">Drinkaware applied</Pill>}
          {v.packshot_quality && <Pill tone="neutral">Packshot quality {v.packshot_quality.score}/100</Pill>}
          {v.palette_harmony && <Pill tone="neutral">Harmony: {v.palette_harmony.scheme}</Pill>}
          {v.generation_ms && <Pill tone="neutral">{(v.generation_ms / 1000).toFixed(1)}s</Pill>}
        </div>
        {v.palette && (
          <div style={{ display: "flex", gap: "6px" }}>
            {v.palette.map((rgb, i) => (
              <span key={i} title={`rgb(${rgb.join(",")})`} style={{ width: 22, height: 22, borderRadius: "50%", background: `rgb(${rgb.join(",")})`, border: "1px solid var(--border-dark)" }} />
            ))}
          </div>
        )}
      </Card>

      {/* ── Errors + confirmations ── */}
      {!v.valid && v.errors?.length > 0 && (
        <Banner tone="error" title="Compliance issues">
          <ul style={{ margin: 0, paddingLeft: "18px", lineHeight: 1.7 }}>
            {v.errors.map((err, i) => {
              const { code, message } = splitErrorCode(err);
              return (
                <li key={i}>
                  {code && <code style={{ marginRight: 6, fontSize: "11px" }}>{code}</code>}
                  {message}
                </li>
              );
            })}
          </ul>
          <div style={{ display: "flex", gap: "10px", marginTop: "12px", flexWrap: "wrap" }}>
            {v.requires_confirmation && (
              <Button variant="danger" onClick={onConfirmPeople} style={{ padding: "8px 16px" }}>
                I hold the rights · retry
              </Button>
            )}
            {v.requires_compliance && (
              <Button onClick={onConfirmDrinkaware} style={{ padding: "8px 16px" }}>
                Apply Drinkaware · retry
              </Button>
            )}
            {navigate && (
              <Button variant="ghost" onClick={() => navigate("/docs")} style={{ padding: "8px 16px" }}>
                Why? Open the rule guide
              </Button>
            )}
          </div>
        </Banner>
      )}

      {v.warnings?.length > 0 && (
        <Banner tone="warning" title="Warnings">
          <ul style={{ margin: 0, paddingLeft: "18px", lineHeight: 1.7 }}>
            {v.warnings.map((w, i) => (
              <li key={i}>{splitErrorCode(w).message}</li>
            ))}
          </ul>
        </Banner>
      )}

      {/* ── Creatives ── */}
      {exported.length > 0 && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "10px" }}>
          <SectionLabel style={{ marginBottom: 0 }}>
            {exported.length} of {formats.length} placements exported · all under 500 KB
          </SectionLabel>
          <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
            {savedBatchId && navigate && (
              <button type="button" onClick={() => navigate("/gallery")} style={{ ...dl, cursor: "pointer", background: "transparent" }}>
                Saved to gallery · {savedBatchId}
              </button>
            )}
            {onDownloadPack && (
              <Button variant="secondary" loading={downloading} onClick={onDownloadPack} style={{ padding: "8px 16px" }}>
                Download campaign pack (.zip)
              </Button>
            )}
          </div>
        </div>
      )}

      {formats.length > 0 && (
        <div style={{ ...styles.gallery, padding: 0 }}>
          {formats.map(([fmt, data]) => (
            <FormatCard key={fmt} fmt={fmt} data={data} meta={v.format_compliance?.[fmt]} />
          ))}
        </div>
      )}
    </div>
  );
}

const dl = {
  fontSize: "12px",
  color: "var(--text-secondary)",
  border: "1px solid var(--border)",
  padding: "6px 14px",
  borderRadius: "100px",
  fontWeight: 500,
  fontFamily: "var(--font-body)",
};
