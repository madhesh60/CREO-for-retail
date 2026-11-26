import { useCallback, useEffect, useState } from "react";

import { api } from "../api.js";
import { useAuth } from "../auth/useAuth.js";
import ComplianceAudit from "../components/ComplianceAudit.jsx";
import { Banner, Button, Card, Pill, ScoreRing, SectionLabel, Spinner } from "../components/ui.jsx";
import { labelize } from "../lib/spec.js";
import styles from "../styles.js";

const STATUS_TONE = { draft: "neutral", in_review: "warning", approved: "success", rejected: "error" };
const STATUSES = ["draft", "in_review", "approved", "rejected"];

function BatchCard({ batch, token, onChange, onDelete, onError }) {
  const [comment, setComment] = useState("");
  const [detail, setDetail] = useState(null);
  const [busy, setBusy] = useState(false);

  const shareUrl = `${window.location.origin}${window.location.pathname}#/share/${batch.batch_id}`;

  const update = async (fn) => {
    setBusy(true);
    try {
      const doc = await fn();
      if (doc) onChange(doc);
    } catch (e) {
      onError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const loadAudit = async () => {
    if (detail) {
      setDetail(null);
      return;
    }
    try {
      setDetail(await api.getBatch(token, batch.batch_id));
    } catch (e) {
      onError(e.message);
    }
  };

  return (
    <Card style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "12px", flexWrap: "wrap" }}>
        <div>
          <p style={{ fontFamily: "var(--font-heading)", fontStyle: "italic", fontSize: "16px", fontWeight: 600, margin: 0 }}>
            {batch.spec?.main_message || "Untitled creative"}
          </p>
          <p style={{ fontSize: "12px", color: "var(--text-muted)", margin: "2px 0 0" }}>
            {new Date(batch.created_at).toLocaleString()} · {labelize(batch.source || "manual")} · {batch.items?.length || 0} placements
            {batch.mood && ` · mood ${batch.mood}`}
            {batch.color && (
              <span style={{ display: "inline-block", width: 10, height: 10, borderRadius: "50%", background: batch.color, border: "1px solid var(--border)", marginLeft: 6, verticalAlign: "middle" }} />
            )}
          </p>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          {batch.design_score != null && <ScoreRing value={batch.design_score} size={40} />}
          <Pill tone={STATUS_TONE[batch.status] || "neutral"}>{labelize(batch.status)}</Pill>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))", gap: "12px" }}>
        {(batch.items || []).map((item) => (
          <div key={item.format} style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
            <img src={item.urls?.png || item.urls?.jpg} alt={item.format} loading="lazy" style={{ ...styles.image, maxHeight: 220, objectFit: "contain", background: "var(--bg)" }} />
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: "11px", color: "var(--text-muted)" }}>
              <span>{labelize(item.format)}</span>
              <span>
                <a href={item.urls?.png} download style={{ textDecoration: "underline" }}>
                  PNG
                </a>{" "}
                ·{" "}
                <a href={item.urls?.jpg} download style={{ textDecoration: "underline" }}>
                  JPG
                </a>
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* review workflow */}
      <div style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap", borderTop: "1px solid var(--border)", paddingTop: "12px" }}>
        <span style={{ fontSize: "12px", color: "var(--text-muted)" }}>Review status</span>
        <select
          value={batch.status}
          disabled={busy}
          onChange={(e) => update(() => api.setBatchStatus(token, batch.batch_id, e.target.value))}
          style={{ ...styles.select, width: "auto", padding: "6px 24px 6px 0", fontSize: "13px" }}
        >
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {labelize(s)}
            </option>
          ))}
        </select>
        <button
          type="button"
          onClick={() => navigator.clipboard?.writeText(shareUrl).then(() => onError(null, "Share link copied to clipboard."))}
          style={linkBtn}
        >
          Copy review link
        </button>
        <button type="button" onClick={loadAudit} style={linkBtn}>
          {detail ? "Hide compliance report" : "Compliance report"}
        </button>
        <button type="button" onClick={() => onDelete(batch.batch_id)} style={{ ...linkBtn, color: "var(--error)", marginLeft: "auto" }}>
          Delete
        </button>
      </div>

      {detail?.compliance_report && (
        <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
          {Object.entries(detail.compliance_report.formats || {}).map(([fmt, res]) => (
            <div key={fmt}>
              <SectionLabel style={{ marginBottom: 4 }}>
                {labelize(fmt)} · {res.pass ? "pass" : "fail"}
              </SectionLabel>
              <ComplianceAudit checks={res.checks} errors={res.errors} />
            </div>
          ))}
        </div>
      )}

      {/* comments */}
      <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
        {(batch.comments || []).map((c) => (
          <div key={c.id} style={{ fontSize: "13px", padding: "8px 12px", background: "var(--bg)", borderRadius: "8px" }}>
            <strong>{c.author}</strong>
            {c.kind === "status" && <Pill tone={STATUS_TONE[c.status]} style={{ marginLeft: 8 }}>{labelize(c.status)}</Pill>}
            <span style={{ color: "var(--text-muted)", fontSize: "11px", marginLeft: 8 }}>{new Date(c.created_at).toLocaleString()}</span>
            <div style={{ color: "var(--text-secondary)", marginTop: 2 }}>{c.text}</div>
          </div>
        ))}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!comment.trim()) return;
            update(() => api.addBatchComment(token, batch.batch_id, comment)).then(() => setComment(""));
          }}
          style={{ display: "flex", gap: "10px" }}
        >
          <input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Leave a review note…" style={{ ...styles.input, padding: "8px 0" }} maxLength={1000} />
          <Button variant="ghost" type="submit" disabled={busy || !comment.trim()} style={{ padding: "6px 14px", fontSize: "11px" }}>
            Post
          </Button>
        </form>
      </div>
    </Card>
  );
}

/** Signed-in user's creatives with the collaborative review workflow. */
export default function Gallery({ navigate }) {
  const { token, user, loading: authLoading } = useAuth();
  const [batches, setBatches] = useState([]);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    try {
      setBatches(await api.cloudImages(token));
      setError(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    load();
  }, [load]);

  const report = (err, info) => {
    if (err) setError(err);
    if (info) {
      setNotice(info);
      setTimeout(() => setNotice(null), 2500);
    }
  };

  if (!authLoading && !user) {
    return (
      <div style={{ minHeight: "calc(100vh - 120px)", display: "grid", placeItems: "center", textAlign: "center", padding: 40 }}>
        <div>
          <h1 style={pageTitle}>Gallery</h1>
          <p style={{ color: "var(--text-muted)", marginBottom: 20 }}>Sign in to keep every generation, route it through review and share it with stakeholders.</p>
          <Button onClick={() => navigate("/login")}>Sign in</Button>
        </div>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: 1200, margin: "0 auto", padding: "48px 40px" }}>
      <h1 style={pageTitle}>Gallery &amp; review</h1>
      <p style={{ fontSize: 14, color: "var(--text-muted)", marginBottom: 32 }}>
        Every signed-in generation is stored with its compliance report. Move batches through draft → in review → approved, leave notes, and share a read-only link.
      </p>

      {notice && <Banner tone="success" style={{ marginBottom: 16 }}>{notice}</Banner>}
      {error && (
        <Banner tone="error" onClose={() => setError(null)} style={{ marginBottom: 16 }}>
          {error}
        </Banner>
      )}

      {loading ? (
        <div style={{ display: "grid", placeItems: "center", padding: 80 }}>
          <Spinner size={26} />
        </div>
      ) : batches.length === 0 ? (
        <Card style={{ textAlign: "center", padding: 48, color: "var(--text-muted)" }}>
          No creatives yet.{" "}
          <button type="button" onClick={() => navigate("/")} style={linkBtn}>
            Generate your first set
          </button>
        </Card>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
          {batches.map((b) => (
            <BatchCard
              key={b.batch_id}
              batch={b}
              token={token}
              onError={report}
              onChange={(doc) => setBatches((prev) => prev.map((x) => (x.batch_id === doc.batch_id ? { ...x, ...doc } : x)))}
              onDelete={async (id) => {
                if (!window.confirm("Delete this batch and its files?")) return;
                try {
                  await api.deleteBatch(token, id);
                  setBatches((prev) => prev.filter((x) => x.batch_id !== id));
                } catch (e) {
                  setError(e.message);
                }
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}

const pageTitle = { fontFamily: "var(--font-display)", fontSize: 40, fontWeight: 700, letterSpacing: "0.04em", textTransform: "uppercase", marginBottom: 6 };
const linkBtn = { background: "none", border: "none", cursor: "pointer", fontSize: 12, fontWeight: 600, color: "var(--text-primary)", textDecoration: "underline", padding: 0 };
