import { useState } from "react";
import { extractSpec, generateImages, generateVariations } from "./api";
import { useAuth } from "./AuthContext";
import ComplianceMeter from "./ComplianceMeter.jsx";
import styles from "./styles.js";
import ImageEditorModal from "./ImageEditorModal.jsx";


export default function Chat({ navigate }) {
  const { token, addColor, user } = useAuth();
  const [form, setForm] = useState({
    main_message: "",
    sub_message: "",
    cta_text: "",
    style: "clean",
    use_ai_background: true,
    background_color: "#ffffff",
    badge_color: "#daa520",
    badge_shape: "",
    tesco_tag: "",
    value_tile_type: "",
    value_tile_text: "",
    clubcard_price: "",
    regular_price: "",
    clubcard_date: ""
  });

  const [products, setProducts] = useState([]);
  const [logo, setLogo] = useState(null);
  const [loading, setLoading] = useState(false);
  const [images, setImages] = useState(null);

  const [editorOpen, setEditorOpen] = useState(false);
  const [editingImage, setEditingImage] = useState(null);
  const [editingType, setEditingType] = useState(""); // "product" | "logo"
  const [editingIndex, setEditingIndex] = useState(-1); // for products


  const [variationsLoading, setVariationsLoading] = useState(false);
  const [variations, setVariations] = useState(null);

  const [isAlcohol, setIsAlcohol] = useState(false);
  const ALCOHOL_KEYWORDS = [
    "alcohol", "wine", "beer", "vodka", "gin", "spirit", "whisky", "whiskey",
    "champagne", "prosecco", "ale", "cider", "lager", "drink", "bottle"
  ];

  const checkAlcohol = (text) =>
    ALCOHOL_KEYWORDS.some(k => text.toLowerCase().includes(k));

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm({ ...form, [name]: value });
    if (name === "main_message" || name === "sub_message") {
      const fullText =
        (name === "main_message" ? value : form.main_message) + " " +
        (name === "sub_message" ? value : form.sub_message);
      setIsAlcohol(checkAlcohol(fullText));
    }
  };

  const generate = async (overrides = {}) => {
    if (products.length === 0 || !logo) {
      alert("Upload at least one product and a logo");
      return;
    }
    setLoading(true);
    setImages(null);
    setVariations(null);

    const currentData = { ...form, ...overrides };
    if (Object.keys(overrides).length > 0) {
      setForm(prev => ({ ...prev, ...overrides }));
    }

    try {
      const extractData = new FormData();
      Object.entries(currentData).forEach(([k, v]) => extractData.append(k, v));

      const spec = await extractSpec(extractData);

      if (overrides.confirm_people) spec.confirm_people = true;
      if (overrides.confirm_drinkaware) spec.confirm_drinkaware = true;
      if (currentData.confirm_people) spec.confirm_people = true;
      if (currentData.confirm_drinkaware) spec.confirm_drinkaware = true;

      if (currentData.use_ai_background) {
        spec.background_color = null;
      }

      const outputs = await generateImages(spec, products, logo, token);
      setImages(outputs);
    } catch (e) {
      console.error(e);
      alert("Error: " + e.message);
    } finally {
      setLoading(false);
    }
  };

  const getVariations = async () => {
    if (products.length === 0 || !logo) {
      alert("Upload at least one product and a logo");
      return;
    }
    setVariationsLoading(true);
    setVariations(null);
    setImages(null);

    try {
      const extractData = new FormData();
      Object.entries(form).forEach(([k, v]) => extractData.append(k, v));

      const spec = await extractSpec(extractData);

      if (form.use_ai_background) {
        spec.background_color = null;
      }

      const results = await generateVariations(spec, products, logo, token);
      setVariations(results);
    } catch (e) {
      console.error(e);
      alert("Error: " + e.message);
    } finally {
      setVariationsLoading(false);
    }
  };

  const isClubcard = form.value_tile_type === "Clubcard Value Tile";

  return (
    <div>
      {/* ── Help & Navigation Banner ── */}
      <div style={{ margin: '24px 40px 0' }}>
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          padding: '16px 24px',
          background: 'var(--surface)',
          border: '1px solid var(--border)',
          borderRadius: '16px',
          fontSize: '13px',
          fontFamily: 'var(--font-body)',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{ color: 'var(--text-secondary)' }}>Need assistance with compliance rules?</span>
            <span
              id="banner-docs-link"
              onClick={() => navigate('/docs')}
              style={{
                fontFamily: 'var(--font-display)',
                fontWeight: 600,
                letterSpacing: '0.05em',
                textTransform: 'uppercase',
                color: 'var(--text-primary)',
                cursor: 'pointer',
                borderBottom: '1.5px solid var(--text-primary)',
                paddingBottom: '1px'
              }}
            >
              Reference Docs
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{ color: 'var(--text-secondary)' }}>Want to view your saved campaigns?</span>
            <span
              id="banner-cloud-link"
              onClick={() => navigate('/cloud')}
              style={{
                fontFamily: 'var(--font-display)',
                fontWeight: 600,
                letterSpacing: '0.05em',
                textTransform: 'uppercase',
                color: 'var(--text-primary)',
                cursor: 'pointer',
                borderBottom: '1.5px solid var(--text-primary)',
                paddingBottom: '1px'
              }}
            >
              Cloud Gallery
            </span>
          </div>
        </div>
      </div>

      {/* ── Two-column workspace ── */}
      <div style={styles.splitPanel}>

        {/* LEFT: uploads + preview */}
        <div style={styles.leftColumn}>
          <div>
            <p style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.1em', color: 'var(--text-muted)', marginBottom: '16px' }}>
              Assets
            </p>
            <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
              <div
                id="upload-products"
                style={{ ...styles.uploadZone, flex: '1 1 180px' }}
                onClick={() => document.getElementById('products-input').click()}
                onMouseEnter={e => e.currentTarget.style.borderColor = 'var(--text-primary)'}
                onMouseLeave={e => e.currentTarget.style.borderColor = 'var(--border-dark)'}
              >
                <p style={styles.uploadZoneTitle}>Product Packshot</p>
                <p style={styles.uploadZoneSubtitle}>Up to 3 images</p>
                <input
                  id="products-input"
                  type="file"
                  multiple
                  style={{ display: 'none' }}
                  onChange={e => setProducts(Array.from(e.target.files).slice(0, 3))}
                />
              </div>

              <div
                id="upload-logo"
                style={{ ...styles.uploadZone, flex: '1 1 180px' }}
                onClick={() => document.getElementById('logo-input').click()}
                onMouseEnter={e => e.currentTarget.style.borderColor = 'var(--text-primary)'}
                onMouseLeave={e => e.currentTarget.style.borderColor = 'var(--border-dark)'}
              >
                <p style={styles.uploadZoneTitle}>Brand Logo</p>
                <p style={styles.uploadZoneSubtitle}>Single image</p>
                <input
                  id="logo-input"
                  type="file"
                  style={{ display: 'none' }}
                  onChange={e => setLogo(e.target.files[0])}
                />
              </div>
            </div>
          </div>

          {/* Preview */}
          {products.length === 0 && !logo ? (
            <div style={{
              display: 'flex', flexDirection: 'column', alignItems: 'center',
              justifyContent: 'center', border: '1.5px dashed var(--border)',
              borderRadius: '8px', padding: '60px 20px', minHeight: '280px',
              color: 'var(--text-muted)', background: 'var(--surface)'
            }}>
              <p style={{ fontSize: '13px', fontWeight: 500 }}>No assets uploaded</p>
              <p style={{ fontSize: '12px', marginTop: '4px' }}>Upload a product and logo above</p>
            </div>
          ) : (
            <div style={styles.previewSection}>
              <p style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.1em', color: 'var(--text-muted)' }}>
                Preview
              </p>
              <div style={styles.previewGrid}>
                 {products.map((prod, idx) => (
                  <div key={idx} style={styles.previewCard}>
                    <span style={styles.previewBadge}>Pack {idx + 1}</span>
                    <img src={URL.createObjectURL(prod)} style={styles.previewThumb} alt={`Product ${idx + 1}`} />
                    <button
                      style={styles.removeBtn}
                      onClick={() => setProducts(prev => prev.filter((_, i) => i !== idx))}
                    >
                      x
                    </button>
                    <button
                      style={{
                        position: 'absolute',
                        bottom: '6px',
                        right: '6px',
                        background: '#111',
                        color: '#fff',
                        border: 'none',
                        borderRadius: '50%',
                        width: '18px',
                        height: '18px',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: '9px',
                        fontWeight: 700,
                      }}
                      title="Edit Image"
                      onClick={() => {
                        setEditingImage(prod);
                        setEditingType("product");
                        setEditingIndex(idx);
                        setEditorOpen(true);
                      }}
                    >
                      ✎
                    </button>
                  </div>
                ))}
                {logo && (
                  <div style={styles.previewCard}>
                    <span style={styles.previewBadge}>Logo</span>
                    <img src={URL.createObjectURL(logo)} style={styles.previewThumb} alt="Logo" />
                    <button style={styles.removeBtn} onClick={() => setLogo(null)}>x</button>
                    <button
                      style={{
                        position: 'absolute',
                        bottom: '6px',
                        right: '6px',
                        background: '#111',
                        color: '#fff',
                        border: 'none',
                        borderRadius: '50%',
                        width: '18px',
                        height: '18px',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: '9px',
                        fontWeight: 700,
                      }}
                      title="Edit Image"
                      onClick={() => {
                        setEditingImage(logo);
                        setEditingType("logo");
                        setEditingIndex(-1);
                        setEditorOpen(true);
                      }}
                    >
                      ✎
                    </button>
                  </div>
                )}

              </div>
            </div>
          )}

          {/* Alcohol advisory (text only, no emoji) */}
          {isAlcohol && (
            <div style={{ padding: '12px 16px', background: 'var(--warning-bg)', border: '1px solid #FDE68A', borderRadius: '6px', fontSize: '13px', color: 'var(--warning)' }}>
              Alcohol keywords detected. Drinkaware lock-up will be required.
            </div>
          )}
        </div>

        {/* RIGHT: form */}
        <div style={styles.rightColumn}>
          <div style={styles.formGrid}>

            {/* Content section */}
            <div style={styles.sectionTitle}>Content</div>

            <div style={styles.fullWidth}>
              <label style={styles.label}>Main Message</label>
              <input
                id="input-main-message"
                name="main_message"
                placeholder="e.g. Summer Sale"
                value={form.main_message}
                onChange={handleChange}
                style={styles.input}
              />
            </div>

            <div style={styles.fullWidth}>
              <label style={styles.label}>Sub Message</label>
              <input
                id="input-sub-message"
                name="sub_message"
                placeholder="e.g. Up to 50% off selected items"
                value={form.sub_message}
                onChange={handleChange}
                style={styles.input}
              />
            </div>

            <div>
              <label style={styles.label}>
                CTA Text
                {isClubcard && (
                  <span style={{ fontWeight: 400, color: 'var(--error)', marginLeft: '6px' }}>
                    (disabled for Clubcard)
                  </span>
                )}
              </label>
              <input
                id="input-cta"
                name="cta_text"
                placeholder="e.g. Shop Now"
                value={isClubcard ? "" : form.cta_text}
                onChange={handleChange}
                disabled={isClubcard}
                style={{ ...styles.input, opacity: isClubcard ? 0.4 : 1, cursor: isClubcard ? 'not-allowed' : 'text' }}
              />
            </div>

            <div>
              <label style={styles.label}>Style</label>
              <input
                id="input-style"
                name="style"
                placeholder="clean / bold"
                value={form.style}
                onChange={handleChange}
                style={styles.input}
              />
            </div>

            {/* Customization section */}
            <div style={styles.sectionTitle}>Customization</div>

            <div style={{ ...styles.fullWidth, display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px' }}>
              <input
                type="checkbox"
                id="toggle-ai-bg"
                name="use_ai_background"
                checked={form.use_ai_background}
                onChange={e => setForm({ ...form, use_ai_background: e.target.checked })}
                style={{ width: '18px', height: '18px', cursor: 'pointer' }}
              />
              <label htmlFor="toggle-ai-bg" style={{ fontSize: '13px', fontWeight: 600, cursor: 'pointer' }}>
                AI Background (Stable Diffusion)
              </label>
            </div>

            {!form.use_ai_background && (
              <div>
                <label style={styles.label}>Background Color</label>
                <div style={styles.colorWrapper}>
                  <input
                    type="color"
                    name="background_color"
                    value={form.background_color}
                    onChange={handleChange}
                    style={styles.colorInput}
                  />
                  <span style={styles.colorValue}>{form.background_color}</span>
                  {user && (
                    <button
                      title="Save to my colors"
                      onClick={() => addColor(form.background_color)}
                      style={{ background: 'none', border: 'none', cursor: 'pointer', fontSize: '11px', color: 'var(--text-muted)', padding: '0 4px' }}
                    >
                      Save
                    </button>
                  )}
                </div>
              </div>
            )}

            <div>
              <label style={styles.label}>Badge Color</label>
              <div style={styles.colorWrapper}>
                <input
                  type="color"
                  name="badge_color"
                  value={form.badge_color}
                  onChange={handleChange}
                  style={styles.colorInput}
                />
                <span style={styles.colorValue}>{form.badge_color}</span>
              </div>
            </div>

            <div>
              <label style={styles.label}>Badge Shape</label>
              <select id="select-badge-shape" name="badge_shape" value={form.badge_shape} onChange={handleChange} style={styles.select}>
                <option value="">Dynamic</option>
                <option value="circle">Circle</option>
                <option value="square">Square</option>
                <option value="hexagon">Hexagon</option>
              </select>
            </div>

            <div>
              <label style={styles.label}>Tesco Tag</label>
              <select id="select-tesco-tag" name="tesco_tag" value={form.tesco_tag} onChange={handleChange} style={styles.select}>
                <option value="">None</option>
                <option value="Only at Tesco">Only at Tesco</option>
                <option value="Available at Tesco">Available at Tesco</option>
                <option value="Selected stores. While stocks last.">Selected stores. While stocks last.</option>
              </select>
            </div>

            <div style={styles.fullWidth}>
              <label style={styles.label}>Value Tile</label>
              <select id="select-value-tile" name="value_tile_type" value={form.value_tile_type} onChange={handleChange} style={styles.select}>
                <option value="">None</option>
                <option value="New">New</option>
                <option value="White Value Tile">White Value Tile</option>
                <option value="Clubcard Value Tile">Clubcard Value Tile</option>
              </select>
            </div>

            {/* Clubcard details */}
            {isClubcard && (
              <div style={{ ...styles.fullWidth, padding: '16px', background: 'var(--surface)', borderRadius: '8px', border: '1px solid var(--border)', marginTop: '4px' }}>
                <p style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.1em', color: '#00539F', marginBottom: '14px' }}>
                  Clubcard Details
                </p>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginBottom: '12px' }}>
                  <div>
                    <label style={styles.label}>Clubcard Price</label>
                    <input id="input-clubcard-price" name="clubcard_price" placeholder="£3.50" value={form.clubcard_price} onChange={handleChange} style={styles.input} />
                  </div>
                  <div>
                    <label style={styles.label}>Regular Price</label>
                    <input id="input-regular-price" name="regular_price" placeholder="£5.00" value={form.regular_price} onChange={handleChange} style={styles.input} />
                  </div>
                </div>
                <div>
                  <label style={styles.label}>End Date (DD/MM)</label>
                  <input id="input-clubcard-date" name="clubcard_date" placeholder="DD/MM" value={form.clubcard_date} onChange={handleChange} style={styles.input} />
                </div>
                <p style={{ fontSize: '12px', color: 'var(--warning)', marginTop: '10px' }}>
                  Mandatory disclaimer ending {form.clubcard_date || 'DD/MM'} will be applied. No CTAs permitted.
                </p>
              </div>
            )}

            {/* White tile details */}
            {form.value_tile_type === "White Value Tile" && (
              <div style={{ ...styles.fullWidth, padding: '16px', background: 'var(--surface)', borderRadius: '8px', border: '1px solid var(--border)', marginTop: '4px' }}>
                <p style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.1em', color: '#00539F', marginBottom: '14px' }}>
                  White Value Tile
                </p>
                <div>
                  <label style={styles.label}>Price</label>
                  <input id="input-tile-price" name="value_tile_text" placeholder="£3.50" value={form.value_tile_text} onChange={handleChange} style={styles.input} />
                </div>
              </div>
            )}

            <div style={styles.fullWidth}>
              <ComplianceMeter spec={form} />
            </div>

            <div style={{ ...styles.fullWidth, display: 'flex', gap: '12px', marginTop: '8px' }}>
              <button
                id="btn-generate"
                style={{ ...styles.button, flex: 1, margin: 0 }}
                onClick={() => generate()}
                disabled={loading || variationsLoading}
              >
                {loading
                  ? <><div className="spinner" style={{ width: '16px', height: '16px' }} /> Generating...</>
                  : 'Generate Creative'
                }
              </button>

              <button
                id="btn-variations"
                style={{
                  ...styles.button,
                  flex: 1,
                  margin: 0,
                  background: 'none',
                  border: '1.5px solid var(--text-primary)',
                  color: 'var(--text-primary)'
                }}
                onClick={getVariations}
                disabled={loading || variationsLoading}
              >
                {variationsLoading
                  ? <><div className="spinner" style={{ width: '16px', height: '16px', borderColor: 'var(--text-primary) var(--text-primary) transparent transparent' }} /> Generating...</>
                  : 'Suggest Variations'
                }
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* ── Variations Suggestions ── */}
      {variations && (
        <div style={{ margin: '0 40px 40px' }}>
          <p style={{ fontFamily: 'var(--font-display)', fontSize: '20px', fontWeight: 700, textTransform: 'uppercase', color: 'var(--text-primary)', marginBottom: '16px' }}>
            Suggested Variations
          </p>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '20px' }}>
            {variations.map((variant) => {
              const firstFormat = Object.keys(variant.creatives).find(k => k !== 'validation');
              const firstCreative = variant.creatives[firstFormat];
              const imgSrc = firstCreative ? (typeof firstCreative === 'string' ? firstCreative : (firstCreative.png || firstCreative.jpg)) : null;

              return (
                <div
                  key={variant.variation_index}
                  style={{
                    background: 'var(--surface)',
                    border: '1px solid var(--border)',
                    borderRadius: '12px',
                    padding: '20px',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'space-between',
                    gap: '12px'
                  }}
                >
                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                      <span style={{ fontSize: '13px', fontWeight: 700, color: 'var(--text-muted)' }}>
                        Variation {variant.variation_index + 1}
                      </span>
                      <span style={{ fontSize: '11px', padding: '2px 8px', borderRadius: '100px', background: 'var(--border)', color: 'var(--text-secondary)' }}>
                        Seed: {variant.seed}
                      </span>
                    </div>
                    {imgSrc ? (
                      <img
                        src={`data:image/png;base64,${imgSrc}`}
                        style={{ width: '100%', borderRadius: '6px', aspectRatio: '1.91', objectFit: 'cover', border: '1px solid var(--border)' }}
                        alt={`Variation ${variant.variation_index + 1}`}
                      />
                    ) : (
                      <div style={{ width: '100%', aspectRatio: '1.91', background: 'var(--border)', borderRadius: '6px', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)' }}>
                        Validation Failed
                      </div>
                    )}
                  </div>
                  
                  <button
                    style={{
                      ...styles.button,
                      margin: 0,
                      padding: '8px 16px',
                      fontSize: '12px',
                      textTransform: 'uppercase',
                      fontWeight: 600,
                      letterSpacing: '0.05em'
                    }}
                    onClick={() => {
                      setImages(variant.creatives);
                      setVariations(null);
                    }}
                  >
                    Use This Variation
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* ── Output ── */}
      {images && (
        <div style={{ margin: '0 40px 60px' }}>

          {/* Mood Engine Details */}
          {images.validation?.mood && (
            <div style={{
              padding: '16px',
              background: 'var(--surface)',
              border: '1px solid var(--border)',
              borderRadius: '8px',
              marginBottom: '16px',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center'
            }}>
              <div>
                <p style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--text-muted)', marginBottom: '4px' }}>
                  Colour Mood Engine
                </p>
                <p style={{ fontSize: '14px', color: 'var(--text-primary)', margin: 0 }}>
                  Detected Product Mood: <strong style={{ color: '#00539F' }}>{images.validation.mood}</strong>
                  {images.validation.bg_attempts && (
                    <span style={{ fontSize: '12px', color: 'var(--text-muted)', marginLeft: '12px' }}>
                      (AI attempts: {images.validation.bg_attempts})
                    </span>
                  )}
                </p>
              </div>

              {images.validation.palette && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Palette:</span>
                  {images.validation.palette.map((color, idx) => (
                    <div
                      key={idx}
                      style={{
                        width: '24px',
                        height: '24px',
                        borderRadius: '50%',
                        background: `rgb(${color.join(',')})`,
                        border: '1.5px solid var(--border-dark)',
                        boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
                      }}
                      title={`RGB(${color.join(',')})`}
                    />
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Classical CV Insights — quality, harmony, per-format compliance */}
          {(images.validation?.packshot_quality || images.validation?.palette_harmony || images.validation?.format_compliance) && (
            <div style={{
              padding: '16px', background: 'var(--surface)', border: '1px solid var(--border)',
              borderRadius: '8px', marginBottom: '16px'
            }}>
              <p style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--text-muted)', marginBottom: '10px' }}>
                Computer Vision Insights
              </p>
              <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
                {images.validation.packshot_quality && (
                  <span style={{ fontSize: '12px', padding: '4px 10px', borderRadius: '100px', background: 'rgba(0,83,159,0.07)', border: '1px solid #BFDBFE', color: '#00539F' }}>
                    Packshot quality: <strong>{images.validation.packshot_quality.score}/100</strong> ({images.validation.packshot_quality.sharp ? 'sharp' : 'soft'}, {images.validation.packshot_quality.exposure})
                  </span>
                )}
                {images.validation.palette_harmony && (
                  <span style={{ fontSize: '12px', padding: '4px 10px', borderRadius: '100px', background: 'rgba(16,185,129,0.08)', border: '1px solid #A7F3D0', color: '#047857' }}>
                    Colour harmony: <strong>{images.validation.palette_harmony.scheme}</strong> ({images.validation.palette_harmony.score}/100)
                  </span>
                )}
              </div>
              {images.validation.format_compliance && (
                <div style={{ display: 'flex', gap: '8px', marginTop: '10px', flexWrap: 'wrap' }}>
                  {Object.entries(images.validation.format_compliance).map(([fmt, res]) => (
                    <span key={fmt} title={res.pass ? 'Compliant' : (res.errors || []).join('; ')}
                      style={{ fontSize: '11px', padding: '3px 9px', borderRadius: '6px',
                        background: res.pass ? 'rgba(16,185,129,0.10)' : 'rgba(220,38,38,0.08)',
                        border: `1px solid ${res.pass ? '#A7F3D0' : '#FECACA'}`,
                        color: res.pass ? '#047857' : '#B91C1C' }}>
                      {res.pass ? '✓' : '✕'} {fmt}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* CNN Classifier result */}
          {images.validation?.category && (
            <div style={{ ...styles.feedbackInfo, marginBottom: '16px' }}>
              <p style={{ fontSize: '12px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--info-text)', marginBottom: '6px' }}>
                CNN Classifier
              </p>
              <p style={{ fontSize: '14px', color: 'var(--info-text)' }}>
                Detected category: <strong>{images.validation.category.toUpperCase()}</strong> with <strong>{images.validation.confidence}%</strong> confidence.
              </p>
              {images.validation.all_scores && (
                <div style={{ display: 'flex', gap: '8px', marginTop: '8px', flexWrap: 'wrap' }}>
                  {Object.entries(images.validation.all_scores).map(([cat, score]) => (
                    <span key={cat} style={{ fontSize: '12px', padding: '2px 8px', borderRadius: '100px', background: 'rgba(29,78,216,0.08)', color: 'var(--info-text)', border: '1px solid #BFDBFE' }}>
                      {cat}: {score}%
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Compliance errors */}
          {images.validation && !images.validation.valid && (
            <div style={{ ...styles.feedbackError, marginBottom: '16px' }}>
              <p style={{ fontSize: '12px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--error)', marginBottom: '8px' }}>
                Compliance Issues
              </p>
              <ul style={{ margin: 0, paddingLeft: '18px', color: 'var(--error)', fontSize: '14px', lineHeight: '1.7' }}>
                {images.validation.errors.map((err, i) => <li key={i}>{err}</li>)}
              </ul>

              {images.validation.requires_confirmation && (
                <div style={{ marginTop: '14px', paddingTop: '14px', borderTop: '1px solid #FECACA' }}>
                  <p style={{ fontSize: '13px', color: 'var(--error)', marginBottom: '10px' }}>
                    People detected in image. Confirm that this is intentional and permitted.
                  </p>
                  <button
                    id="btn-confirm-people"
                    style={{ ...styles.button, width: 'auto', padding: '10px 24px', marginTop: 0, background: 'var(--error)' }}
                    onClick={() => generate({ confirm_people: true })}
                  >
                    Confirm Human and Retry
                  </button>
                </div>
              )}

              {images.validation.requires_compliance && (
                <div style={{ marginTop: '14px', paddingTop: '14px', borderTop: '1px solid #FECACA' }}>
                  <p style={{ fontSize: '13px', color: 'var(--error)', marginBottom: '10px' }}>
                    Alcohol product detected. Apply the mandatory Drinkaware warning to proceed.
                  </p>
                  <button
                    id="btn-confirm-drinkaware"
                    style={{ ...styles.button, width: 'auto', padding: '10px 24px', marginTop: 0, background: '#111' }}
                    onClick={() => generate({ confirm_drinkaware: true })}
                  >
                    Apply Drinkaware and Retry
                  </button>
                </div>
              )}
            </div>
          )}

          {/* Warnings */}
          {images.validation?.warnings?.length > 0 && (
            <div style={{ ...styles.feedbackWarning, marginBottom: '16px' }}>
              <p style={{ fontSize: '12px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--warning)', marginBottom: '8px' }}>
                Warnings
              </p>
              <ul style={{ margin: 0, paddingLeft: '18px', color: 'var(--warning)', fontSize: '14px', lineHeight: '1.7' }}>
                {images.validation.warnings.map((warn, i) => <li key={i}>{warn}</li>)}
              </ul>
            </div>
          )}

          {/* Generated creatives */}
          <div style={styles.gallery}>
            {Object.entries(images)
              .filter(([k]) => k !== 'validation')
              .map(([fmt, data]) => {
                const imgSrc = typeof data === 'string' ? data : (data?.png || data?.jpg);
                if (!imgSrc) return null;
                return (
                  <div key={fmt} style={styles.card}>
                    <p style={styles.cardTitle}>{fmt}</p>
                    <img
                      src={`data:image/png;base64,${imgSrc}`}
                      style={styles.image}
                      alt={fmt}
                    />
                    <div style={{ display: 'flex', gap: '8px', marginTop: '14px' }}>
                      {typeof data === 'object' && data?.png && (
                        <a
                          href={`data:image/png;base64,${data.png}`}
                          download={`creative_${fmt}.png`}
                          style={{ fontSize: '12px', color: 'var(--text-secondary)', border: '1px solid var(--border)', padding: '6px 14px', borderRadius: '100px', fontWeight: 500 }}
                        >
                          Download PNG
                        </a>
                      )}
                      {typeof data === 'object' && data?.jpg && (
                        <a
                          href={`data:image/jpeg;base64,${data.jpg}`}
                          download={`creative_${fmt}.jpg`}
                          style={{ fontSize: '12px', color: 'var(--text-secondary)', border: '1px solid var(--border)', padding: '6px 14px', borderRadius: '100px', fontWeight: 500 }}
                        >
                          Download JPG
                        </a>
                      )}
                    </div>
                  </div>
                );
              })}
          </div>
        </div>
      )}

      <ImageEditorModal
        isOpen={editorOpen}
        onClose={() => {
          setEditorOpen(false);
          setEditingImage(null);
        }}
        imageFile={editingImage}
        onSave={(newFile) => {
          if (editingType === "product") {
            setProducts((prev) => {
              const updated = [...prev];
              updated[editingIndex] = newFile;
              return updated;
            });
          } else if (editingType === "logo") {
            setLogo(newFile);
          }
        }}
      />
    </div>
  );
}