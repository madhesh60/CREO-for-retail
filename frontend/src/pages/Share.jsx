import { useEffect, useState } from "react";

import { api } from "../api.js";
import ComplianceAudit from "../components/ComplianceAudit.jsx";
import { Banner, Button, Card, Pill, ScoreRing, SectionLabel, Spinner } from "../components/ui.jsx";
import { labelize } from "../lib/spec.js";
import styles from "../styles.js";

const STATUS_TONE = { draft: "neutral", in_review: "warning", approved: "success", rejected: "error" };

/** Public, read-only review page for stakeholders without an account. */
export default function Share({ batchId }) {
  const [doc, setDoc] = useState(null);
  const [error, setError] = useState(null);
  const [author, setAuthor] = useState("");
  const [text, setText] = useState("");
  const [posting, setPosting] = useState(false);

  useEffect(() => {
    api.share(batchId).then(setDoc).catch((e) => setError(e.message));
  }, [batchId]);

  const post = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    setPosting(true);
    try {
      setDoc(await api.shareComment(batchId, author || "Reviewer", text));
      setText("");
    } catch (err) {
      setError(err.message);
    } finally {
      setPosting(false);
    }
  };

  if (error) {
    return (
      <div style={{ padding: 60, maxWidth: 720, margin: "0 auto" }}>
        <Banner tone="error" title="Review link unavailable">{error}</Banner>
      </div>
    );
  }
  if (!doc) {
    return (
      <div style={{ display: "grid", placeItems: "center", padding: 120 }}>
        <Spinner size={26} />
      </div>
    );
  }

  const report = doc.compliance_report || {};

  return (
    <div style={{ maxWidth: 1100, margin: "0 auto", padding: "48px 40px", display: "flex", flexDirection: "column", gap: 20 }}>
      <div>
        <SectionLabel>Creative review</SectionLabel>
        <h1 style={{ fontFamily: "var(--font-display)", fontSize: 36, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.04em", margin: 0 }}>
          {doc.spec?.main_message}
        </h1>
        <p style={{ color: "var(--text-muted)", margin: "4px 0 0" }}>{doc.spec?.sub_message}</p>
      </div>

      <Card style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap" }}>
        <Pill tone={STATUS_TONE[doc.status] || "neutral"} style={{ fontSize: 13 }}>{labelize(doc.status)}</Pill>
        <Pill tone={report.overall_pass ? "success" : "error"}>{report.overall_pass ? "Compliance: pass" : "Compliance: issues"}</Pill>
        {doc.design_score != null && <ScoreRing value={doc.design_score} label="Design score" size={48} />}
        {doc.mood && <Pill tone="brand">Mood {doc.mood}</Pill>}
        {doc.category && <Pill tone="info">{doc.category}</Pill>}
        <span style={{ fontSize: 12, color: "var(--text-muted)", marginLeft: "auto" }}>{new Date(doc.created_at).toLocaleString()}</span>
      </Card>

      <div style={{ ...styles.gallery, padding: 0 }}>
        {(doc.items || []).map((item) => (
          <Card key={item.format}>
            <p style={styles.cardTitle}>{labelize(item.format)}</p>
            <img src={item.urls?.png || item.urls?.jpg} alt={item.format} style={styles.image} />
            <div style={{ display: "flex", gap: 8, marginTop: 10, fontSize: 12 }}>
              <a href={item.urls?.png} download style={{ textDecoration: "underline" }}>PNG</a>
              <a href={item.urls?.jpg} download style={{ textDecoration: "underline" }}>JPG</a>
              {item.design_score != null && <span style={{ color: "var(--text-muted)" }}>design {item.design_score}</span>}
            </div>
          </Card>
        ))}
      </div>

      {report.formats && (
        <Card>
          <SectionLabel>Compliance evidence</SectionLabel>
          {Object.entries(report.formats).map(([fmt, res]) => (
            <div key={fmt} style={{ marginBottom: 14 }}>
              <strong style={{ fontSize: 13 }}>{labelize(fmt)}</strong>
              <ComplianceAudit checks={res.checks} errors={res.errors} />
            </div>
          ))}
        </Card>
      )}

      <Card>
        <SectionLabel>Review notes</SectionLabel>
        <div style={{ display: "flex", flexDirection: "column", gap: 8, marginBottom: 12 }}>
          {(doc.comments || []).length === 0 && <p style={{ fontSize: 13, color: "var(--text-muted)" }}>No notes yet.</p>}
          {(doc.comments || []).map((c) => (
            <div key={c.id} style={{ fontSize: 13, padding: "8px 12px", background: "var(--bg)", borderRadius: 8 }}>
              <strong>{c.author}</strong>
              <span style={{ color: "var(--text-muted)", fontSize: 11, marginLeft: 8 }}>{new Date(c.created_at).toLocaleString()}</span>
              <div style={{ color: "var(--text-secondary)", marginTop: 2 }}>{c.text}</div>
            </div>
          ))}
        </div>
        <form onSubmit={post} style={{ display: "grid", gridTemplateColumns: "1fr 2fr auto", gap: 10 }}>
          <input value={author} onChange={(e) => setAuthor(e.target.value)} placeholder="Your name" style={styles.input} maxLength={80} />
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Feedback for the advertiser…" style={styles.input} maxLength={1000} />
          <Button type="submit" variant="secondary" loading={posting} disabled={!text.trim()} style={{ padding: "8px 16px" }}>
            Post
          </Button>
        </form>
      </Card>
    </div>
  );
}
