import { useEffect, useState } from "react";

import { api } from "../api.js";
import { Banner, Button, Card, Pill } from "../components/ui.jsx";
import styles from "../styles.js";

/**
 * Stable Diffusion concept studio. Works only when the backend has the AI stack
 * installed (reported by /health); otherwise explains how to enable it.
 */
export default function AIStudio() {
  const [prompt, setPrompt] = useState("");
  const [imageUrl, setImageUrl] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [caps, setCaps] = useState(null);

  useEffect(() => {
    api.health().then((h) => setCaps(h.capabilities)).catch(() => setCaps(null));
  }, []);

  const generate = async () => {
    if (!prompt.trim()) return;
    setLoading(true);
    setError("");
    setImageUrl(null);
    try {
      setImageUrl(await api.aiGenerate(`${prompt}. Clean retail backdrop, no text, no people, no logos.`));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const available = caps?.stable_diffusion;

  return (
    <div style={{ maxWidth: 760, margin: "0 auto", padding: "48px 40px" }}>
      <h1 style={{ fontFamily: "var(--font-display)", fontSize: 40, fontWeight: 700, letterSpacing: "0.04em", textTransform: "uppercase", marginBottom: 8 }}>AI Studio</h1>
      <p style={{ fontSize: 15, color: "var(--text-muted)", marginBottom: 24 }}>
        Preview Stable Diffusion backgrounds with the same compliance-aware negative prompt the pipeline uses (no text, people, logos or price tags).
      </p>

      <div style={{ display: "flex", gap: 8, marginBottom: 24, flexWrap: "wrap" }}>
        <Pill tone={available ? "success" : "warning"}>{caps ? (available ? "Stable Diffusion online" : "Stable Diffusion not installed on this server") : "Checking server…"}</Pill>
        {caps && <Pill tone="neutral">mode: {caps.sd_mode}</Pill>}
        {caps && <Pill tone={caps.neural_background_removal ? "success" : "neutral"}>{caps.neural_background_removal ? "U²-Net background removal" : "Colour-key background removal"}</Pill>}
      </div>

      {caps && !available && (
        <Banner tone="info" title="How to enable" style={{ marginBottom: 24 }}>
          Install the optional AI stack on the backend (<code>pip install -r requirements-ai.txt</code>) and set <code>CREO_SD_MODE=auto</code>. Creative generation keeps working without it using the mood-gradient engine.
        </Banner>
      )}

      <Card style={{ display: "flex", flexDirection: "column", gap: 18 }}>
        <div>
          <label style={styles.label}>Describe the backdrop</label>
          <input id="aigen-prompt" value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="e.g. soft warm cream studio gradient" style={styles.input} maxLength={300} />
        </div>
        <Button onClick={generate} loading={loading} disabled={!prompt.trim() || !available}>
          Generate concept
        </Button>
        {error && <Banner tone="error">{error}</Banner>}
        {imageUrl && (
          <div style={{ borderRadius: 10, overflow: "hidden", border: "1px solid var(--border)" }}>
            <img src={imageUrl} alt="Generated concept" style={{ width: "100%", display: "block" }} />
            <div style={{ padding: "12px 16px", background: "var(--surface)", fontSize: 12, color: "var(--text-muted)", borderTop: "1px solid var(--border)" }}>
              Concept preview only. Production backgrounds are validated by the CV checker before use.
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
