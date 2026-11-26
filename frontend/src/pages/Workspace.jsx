import { useCallback, useEffect, useMemo, useState } from "react";

import { api } from "../api.js";
import { useAuth } from "../auth/useAuth.js";
import AssetPanel from "../components/AssetPanel.jsx";
import BriefForm from "../components/BriefForm.jsx";
import ImageEditorModal from "../components/ImageEditorModal.jsx";
import ResultsPanel from "../components/ResultsPanel.jsx";
import { Banner, Button } from "../components/ui.jsx";
import VariationsGrid from "../components/VariationsGrid.jsx";
import { EMPTY_FORM, buildSpec, detectAlcohol } from "../lib/spec.js";
import styles from "../styles.js";

/**
 * The creative workspace: assets on the left, brief on the right, results below.
 * Four ways to generate: Generate, Suggest variations, Autopilot, Campaign pack.
 */
export default function Workspace({ navigate }) {
  const { token, user } = useAuth();

  const [rules, setRules] = useState(null);
  const [formats, setFormats] = useState([]);
  const [selectedFormats, setSelectedFormats] = useState([]);

  const [form, setForm] = useState(EMPTY_FORM);
  const [products, setProducts] = useState([]);
  const [logo, setLogo] = useState(null);

  const [results, setResults] = useState(null);
  const [autopilotMeta, setAutopilotMeta] = useState(null);
  const [variations, setVariations] = useState(null);
  const [busy, setBusy] = useState(null); // 'generate' | 'variations' | 'autopilot' | 'pack' | null
  const [error, setError] = useState(null);
  const [savedBatchId, setSavedBatchId] = useState(null);

  const [editor, setEditor] = useState({ open: false, type: null, index: -1, file: null });

  useEffect(() => {
    api.rules().then(setRules).catch(() => setRules(null));
    api
      .formats()
      .then((list) => {
        setFormats(list);
        setSelectedFormats(list.map((f) => f.key));
      })
      .catch(() => setFormats([]));
  }, []);

  const spec = useMemo(() => buildSpec(form, { formats: selectedFormats }), [form, selectedFormats]);
  const alcoholHint = detectAlcohol(`${form.main_message} ${form.sub_message}`, rules?.alcohol_keywords || []);
  const assetsReady = products.length > 0 && Boolean(logo);
  const copyContext = { category: results?.validation?.category, mood: results?.validation?.mood };

  const fail = (e) => setError(e?.message || String(e));

  const run = useCallback(
    async (kind, fn) => {
      if (!assetsReady) {
        setError("Upload at least one product packshot and a logo first.");
        return;
      }
      setBusy(kind);
      setError(null);
      try {
        await fn();
      } catch (e) {
        fail(e);
      } finally {
        setBusy(null);
      }
    },
    [assetsReady],
  );

  const generate = (confirm = {}) =>
    run("generate", async () => {
      setVariations(null);
      setAutopilotMeta(null);
      const out = await api.generateImages({
        spec: buildSpec(form, { ...confirm, formats: selectedFormats }),
        products,
        logo,
        formats: selectedFormats,
        token,
      });
      setResults(out);
      setSavedBatchId(out.validation?.batch_id || null);
    });

  const suggestVariations = () =>
    run("variations", async () => {
      setResults(null);
      setAutopilotMeta(null);
      setVariations(await api.generateVariations({ spec, products, logo, formats: selectedFormats }));
    });

  const autopilot = (confirm = {}) =>
    run("autopilot", async () => {
      setVariations(null);
      const overrides = {
        value_tile_type: form.value_tile_type || undefined,
        value_tile_text: form.value_tile_text || undefined,
        clubcard_price: form.clubcard_price || undefined,
        clubcard_date: form.clubcard_date || undefined,
        tesco_tag: form.tesco_tag || undefined,
        ...confirm,
      };
      const out = await api.autopilot({ products, logo, overrides, formats: selectedFormats, token });
      setResults(out);
      setAutopilotMeta(out.autopilot);
      setSavedBatchId(out.validation?.batch_id || null);
      if (out.spec) {
        setForm((prev) => ({
          ...prev,
          main_message: out.spec.main_message || prev.main_message,
          sub_message: out.spec.sub_message || prev.sub_message,
          tesco_tag: out.spec.tesco_tag || prev.tesco_tag,
        }));
      }
    });

  const downloadPack = () =>
    run("pack", async () => {
      const { blob, filename } = await api.campaignPack({ spec, products, logo, formats: selectedFormats });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    });

  const confirmPeople = () => (autopilotMeta ? autopilot({ confirm_people: true }) : generate({ confirmPeople: true }));
  const confirmDrinkaware = () => generate({ confirmDrinkaware: true });

  return (
    <div>
      <div style={{ margin: "24px 40px 0" }}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            padding: "14px 24px",
            background: "var(--surface)",
            border: "1px solid var(--border)",
            borderRadius: "16px",
            fontSize: "13px",
            gap: "16px",
            flexWrap: "wrap",
          }}
        >
          <span style={{ color: "var(--text-secondary)" }}>
            Upload a packshot and a logo, write the brief (or let <strong>Autopilot</strong> write it), and CREO renders every placement, verifies each one with computer vision and exports PNG + JPEG under 500 KB.
          </span>
          <span style={{ display: "flex", gap: "16px" }}>
            <button type="button" onClick={() => navigate("/docs")} style={navLink}>
              Rule guide
            </button>
            <button type="button" onClick={() => navigate("/gallery")} style={navLink}>
              Gallery &amp; reviews
            </button>
          </span>
        </div>
      </div>

      {error && (
        <div style={{ margin: "16px 40px 0" }}>
          <Banner tone="error" title="Something went wrong" onClose={() => setError(null)}>
            {error}
          </Banner>
        </div>
      )}

      <div style={styles.splitPanel}>
        <div style={styles.leftColumn}>
          <AssetPanel
            products={products}
            setProducts={setProducts}
            logo={logo}
            setLogo={setLogo}
            alcoholHint={alcoholHint}
            onError={fail}
            onEdit={(type, index, file) => setEditor({ open: true, type, index, file })}
          />

          <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
            <Button variant="brand" loading={busy === "autopilot"} disabled={Boolean(busy) || !assetsReady} onClick={() => autopilot()} id="btn-autopilot">
              Autopilot · write &amp; build it for me
            </Button>
            <p style={{ fontSize: "12px", color: "var(--text-muted)", textAlign: "center" }}>
              Classifies the product, detects its colour mood, writes compliant copy and renders every placement.
            </p>
          </div>
        </div>

        <div style={styles.rightColumn}>
          <BriefForm
            form={form}
            setForm={setForm}
            spec={spec}
            rules={rules}
            formats={formats}
            selectedFormats={selectedFormats}
            setSelectedFormats={setSelectedFormats}
            logo={logo}
            copyContext={copyContext}
            onError={fail}
          />

          <div style={{ display: "flex", gap: "12px", marginTop: "20px", flexWrap: "wrap" }}>
            <Button id="btn-generate" loading={busy === "generate"} disabled={Boolean(busy)} onClick={() => generate()} style={{ flex: 1 }}>
              Generate creatives
            </Button>
            <Button id="btn-variations" variant="secondary" loading={busy === "variations"} disabled={Boolean(busy)} onClick={suggestVariations} style={{ flex: 1 }}>
              Suggest variations
            </Button>
          </div>
          {user?.colors?.length > 0 && (
            <p style={{ fontSize: "12px", color: "var(--text-muted)", marginTop: "10px" }}>
              Tip: with saved brand colours you can generate a full set per colour from the gallery after your first run.
            </p>
          )}
        </div>
      </div>

      {(variations || results) && (
        <div style={{ margin: "0 40px 60px", display: "flex", flexDirection: "column", gap: "24px" }}>
          <VariationsGrid
            variations={variations}
            onUse={(creatives) => {
              setResults(creatives);
              setVariations(null);
            }}
          />
          <ResultsPanel
            results={results}
            autopilot={autopilotMeta}
            onConfirmPeople={confirmPeople}
            onConfirmDrinkaware={confirmDrinkaware}
            onDownloadPack={downloadPack}
            downloading={busy === "pack"}
            savedBatchId={savedBatchId}
            navigate={navigate}
          />
        </div>
      )}

      <ImageEditorModal
        isOpen={editor.open}
        onClose={() => setEditor({ open: false, type: null, index: -1, file: null })}
        imageFile={editor.file}
        onSave={(newFile) => {
          if (editor.type === "product") {
            setProducts((prev) => prev.map((p, i) => (i === editor.index ? newFile : p)));
          } else if (editor.type === "logo") {
            setLogo(newFile);
          }
        }}
      />
    </div>
  );
}

const navLink = {
  fontFamily: "var(--font-display)",
  fontWeight: 600,
  letterSpacing: "0.05em",
  textTransform: "uppercase",
  color: "var(--text-primary)",
  cursor: "pointer",
  background: "none",
  border: "none",
  borderBottom: "1.5px solid var(--text-primary)",
  padding: "0 0 1px",
  fontSize: "12px",
};
