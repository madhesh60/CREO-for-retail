// Chat.jsx
import { useState } from "react";
import { extractSpec, generateImages } from "./api";
import { useAuth } from "./AuthContext";
import styles from "./styles.js";

export default function Chat() {
  const { token, addColor, user } = useAuth();
  const [form, setForm] = useState({
    main_message: "",
    sub_message: "",
    cta_text: "",
    style: "clean",
    background_color: "#a8ddef", // Default light blue
    badge_color: "#daa520", // Default gold
    badge_shape: "",
    tesco_tag: "",
    value_tile_type: "",
    clubcard_price: "",
    regular_price: "",
    clubcard_date: ""
  });

  const [products, setProducts] = useState([]); // Multiple products
  const [logo, setLogo] = useState(null);
  const [loading, setLoading] = useState(false);
  const [images, setImages] = useState(null);

  const [isAlcohol, setIsAlcohol] = useState(false);
  const ALCOHOL_KEYWORDS = [
    "alcohol", "wine", "beer", "vodka", "gin", "spirit", "whisky", "whiskey",
    "champagne", "prosecco", "ale", "cider", "lager", "drink", "bottle"
  ];

  const checkAlcohol = (text) => {
    return ALCOHOL_KEYWORDS.some(k => text.toLowerCase().includes(k));
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm({ ...form, [name]: value });

    // Check alcohol for warning
    if (name === "main_message" || name === "sub_message") {
      const fullText = (name === "main_message" ? value : form.main_message) + " " +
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

    // Merge form with overrides for this specific request
    const currentData = { ...form, ...overrides };

    // Also update state so it persists for future clicks
    if (Object.keys(overrides).length > 0) {
      setForm(prev => ({ ...prev, ...overrides }));
    }

    try {
      // -------- STEP 1: EXTRACT --------
      const extractData = new FormData();
      Object.entries(currentData).forEach(([k, v]) =>
        extractData.append(k, v)
      );

      const spec = await extractSpec(extractData);

      // Ensure overrides are carried over to spec if extracted spec doesn't have them
      if (overrides.confirm_people) spec.confirm_people = true;
      if (overrides.confirm_drinkaware) spec.confirm_drinkaware = true;
      if (currentData.confirm_people) spec.confirm_people = true;
      if (currentData.confirm_drinkaware) spec.confirm_drinkaware = true;

      // -------- STEP 2: GENERATE --------
      // Pass 'products' array to api function
      const outputs = await generateImages(spec, products, logo, token);
      setImages(outputs);

    } catch (e) {
      console.error(e);
      alert("Error: " + e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: '32px 0' }}>
        <div style={styles.splitPanel}>
          {/* LEFT COLUMN: Upload Zones and Previews */}
          <div style={styles.leftColumn}>
            <div style={{ ...styles.sectionTitle, marginBottom: '0px' }}>Assets & Live Preview</div>
            
            <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap' }}>
              {/* Product Packshots Dropzone */}
              <div 
                style={{ ...styles.uploadZone, flex: '1 1 180px' }} 
                onClick={() => document.getElementById('products-input').click()}
              >
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ color: '#4f46e5' }}>
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="17 8 12 3 7 8" />
                  <line x1="12" y1="3" x2="12" y2="15" />
                </svg>
                <p style={styles.uploadZoneTitle}>Product Packshot(s)</p>
                <p style={styles.uploadZoneSubtitle}>Upload up to 3 files</p>
                <input
                  id="products-input"
                  type="file"
                  multiple
                  style={{ display: 'none' }}
                  onChange={(e) => setProducts(Array.from(e.target.files).slice(0, 3))}
                />
              </div>

              {/* Logo Dropzone */}
              <div 
                style={{ ...styles.uploadZone, flex: '1 1 180px' }} 
                onClick={() => document.getElementById('logo-input').click()}
              >
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ color: '#7c3aed' }}>
                  <rect x="3" y="3" width="18" height="18" rx="2" ry="2" />
                  <circle cx="8.5" cy="8.5" r="1.5" />
                  <polyline points="21 15 16 10 5 21" />
                </svg>
                <p style={styles.uploadZoneTitle}>Brand Logo</p>
                <p style={styles.uploadZoneSubtitle}>Upload logo image</p>
                <input
                  id="logo-input"
                  type="file"
                  style={{ display: 'none' }}
                  onChange={(e) => setLogo(e.target.files[0])}
                />
              </div>
            </div>

            {/* Preview Section */}
            {products.length === 0 && !logo ? (
              /* Visual Placeholder matching the user's mockup */
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', border: '1px solid #cbd5e1', borderRadius: '16px', padding: '60px 20px', minHeight: '300px', backgroundColor: '#f8fafc', color: '#94a3b8' }}>
                <div style={{ width: '120px', height: '100px', border: '2px solid #cbd5e1', borderRadius: '12px', display: 'flex', alignItems: 'center', justifyContent: 'center', marginBottom: '16px', position: 'relative' }}>
                  <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ color: '#cbd5e1' }}>
                    <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" />
                    <circle cx="12" cy="13" r="4" />
                  </svg>
                  <div style={{ position: 'absolute', bottom: '-8px', right: '-8px', width: '24px', height: '24px', borderRadius: '50%', backgroundColor: '#fff', border: '2px solid #cbd5e1', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 'bold', fontSize: '14px', color: '#cbd5e1' }}>+</div>
                </div>
                <span style={{ fontWeight: 'bold', fontSize: '16px', color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Upload the Image</span>
              </div>
            ) : (
              <div style={styles.previewSection}>
                <div style={{ ...styles.sectionTitle, marginBottom: '8px' }}>Uploaded Media Previews</div>
                <div style={styles.previewGrid}>
                  {products.map((prod, idx) => (
                    <div key={idx} style={styles.previewCard}>
                      <span style={styles.previewBadge}>Packshot {idx + 1}</span>
                      <img src={URL.createObjectURL(prod)} style={styles.previewThumb} alt={`Product ${idx+1}`} />
                      <button style={styles.removeBtn} onClick={() => setProducts(prev => prev.filter((_, i) => i !== idx))}>✕</button>
                    </div>
                  ))}
                  {logo && (
                    <div style={styles.previewCard}>
                      <span style={styles.previewBadge}>Logo</span>
                      <img src={URL.createObjectURL(logo)} style={styles.previewThumb} alt="Logo" />
                      <button style={styles.removeBtn} onClick={() => setLogo(null)}>✕</button>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* RIGHT COLUMN: Configuration Form */}
          <div style={styles.rightColumn}>
            <div style={styles.formGrid}>
              <div style={styles.sectionTitle}>Content</div>

              <div style={styles.fullWidth}>
                <label style={styles.label}>Main Message</label>
                <input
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
                  name="sub_message"
                  placeholder="e.g. Up to 50% Off"
                  value={form.sub_message}
                  onChange={handleChange}
                  style={styles.input}
                />
              </div>

              <div>
                <label style={styles.label}>
                  CTA Text {form.value_tile_type === "Clubcard Value Tile" && <span style={{ color: '#cc0000', fontSize: '12px' }}>(Disabled for Clubcard)</span>}
                </label>
                <input
                  name="cta_text"
                  placeholder="e.g. Shop Now"
                  value={form.value_tile_type === "Clubcard Value Tile" ? "" : form.cta_text}
                  onChange={handleChange}
                  style={{ ...styles.input, opacity: form.value_tile_type === "Clubcard Value Tile" ? 0.5 : 1, cursor: form.value_tile_type === "Clubcard Value Tile" ? 'not-allowed' : 'text' }}
                  disabled={form.value_tile_type === "Clubcard Value Tile"}
                />
              </div>

              <div>
                <label style={styles.label}>Style</label>
                <input
                  name="style"
                  placeholder="clean / bold"
                  value={form.style}
                  onChange={handleChange}
                  style={styles.input}
                />
              </div>

              <div style={styles.sectionTitle}>Customization</div>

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
                      onClick={() => addColor(form.background_color)}
                      title="Save to my colors"
                      style={{
                        border: 'none',
                        background: 'none',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        padding: '0 4px',
                        opacity: 0.6
                      }}
                    >
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ color: '#64748b' }}>
                        <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z" />
                        <polyline points="17 21 17 13 7 13 7 21" />
                        <polyline points="7 3 7 8 15 8" />
                      </svg>
                    </button>
                  )}
                </div>
              </div>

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

              <div style={styles.fullWidth}>
                <label style={styles.label}>Badge Shape</label>
                <select
                  name="badge_shape"
                  value={form.badge_shape}
                  onChange={handleChange}
                  style={styles.select}
                >
                  <option value="">Random (Dynamic)</option>
                  <option value="circle">Circle</option>
                  <option value="square">Square</option>
                  <option value="hexagon">Hexagon</option>
                </select>
              </div>

              <div style={styles.fullWidth}>
                <label style={styles.label}>Tesco Tag (Mandatory for Tesco/Pinterest)</label>
                <select
                  name="tesco_tag"
                  value={form.tesco_tag}
                  onChange={handleChange}
                  style={styles.select}
                >
                  <option value="">None</option>
                  <option value="Only at Tesco">Only at Tesco</option>
                  <option value="Available at Tesco">Available at Tesco</option>
                  <option value="Selected stores. While stocks last.">Selected stores. While stocks last.</option>
                </select>
              </div>

              <div style={styles.fullWidth}>
                <label style={styles.label}>Value Tile</label>
                <select name="value_tile_type" value={form.value_tile_type} onChange={handleChange} style={styles.select}>
                  <option value="">None</option>
                  <option value="New">New</option>
                  <option value="White Value Tile">White Value Tile</option>
                  <option value="Clubcard Value Tile">Clubcard Value Tile</option>
                </select>
              </div>

              {form.value_tile_type === "Clubcard Value Tile" && (
                <div style={{ ...styles.fullWidth, padding: '12px', background: '#FFFDE7', borderRadius: '8px', border: '1px solid #FFD600', marginBottom: '20px' }}>
                  <div style={{ color: '#00539F', fontWeight: 'bold', marginBottom: '8px', fontSize: '14px' }}>Clubcard Details</div>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px', marginBottom: '10px' }}>
                    <div>
                      <label style={{ fontSize: '12px', color: '#666' }}>Clubcard Price</label>
                      <input name="clubcard_price" placeholder="£3.50" value={form.clubcard_price} onChange={handleChange} style={{ ...styles.input, width: '100%' }} />
                    </div>
                    <div>
                      <label style={{ fontSize: '12px', color: '#666' }}>Regular Price</label>
                      <input name="regular_price" placeholder="£5.00" value={form.regular_price} onChange={handleChange} style={{ ...styles.input, width: '100%' }} />
                    </div>
                  </div>
                  <div>
                    <label style={{ fontSize: '12px', color: '#666' }}>End Date (Strictly DD/MM)</label>
                    <input name="clubcard_date" placeholder="DD/MM" value={form.clubcard_date} onChange={handleChange} style={{ ...styles.input, width: '100%' }} />
                  </div>
                  <div style={{ fontSize: '11px', color: '#E65100', marginTop: '8px', padding: '4px', background: 'rgba(230, 81, 0, 0.1)', borderRadius: '4px' }}>
                    <strong>Warning:</strong> Mandatory disclaimer ending in <b>{form.clubcard_date || 'DD/MM'}</b> will be applied. No CTAs permitted.
                  </div>
                </div>
              )}

              <div style={styles.fullWidth}>
                <button style={styles.button} onClick={() => generate()}>
                  {loading ? <div className="spinner" style={{ width: '20px', height: '20px', borderTopColor: '#fff' }}></div> : "Generate Creative"}
                </button>
              </div>
            </div>
          </div>
        </div>

        {images && (
          <div style={styles.gallery}>

            {/* Validation Feedback */}
            {images.validation && !images.validation.valid && (
              <div style={{ ...styles.fullWidth, padding: '16px', backgroundColor: '#fff0f0', border: '1px solid #ffcccc', borderRadius: '8px', marginBottom: '20px' }}>
                <h4 style={{ color: '#cc0000', margin: '0 0 8px 0' }}>Compliance Issues Detected:</h4>
                <ul style={{ margin: 0, paddingLeft: '20px', color: '#cc0000' }}>
                  {images.validation.errors.map((err, i) => (
                    <li key={i}>{err}</li>
                  ))}
                </ul>

                {/* People Confirmation Button */}
                {images.validation.requires_confirmation && (
                  <div style={{ marginTop: '16px', borderTop: '1px solid #ffcccc', paddingTop: '12px' }}>
                    <p style={{ color: '#cc0000', fontSize: '14px', marginBottom: '8px' }}>
                      User confirmation required: detected people in image. By proceeding, you confirm this person logic is integral to the campaign.
                    </p>
                    <button
                      style={{
                        backgroundColor: '#cc0000', color: 'white', border: 'none', padding: '8px 16px',
                        borderRadius: '4px', cursor: 'pointer', fontSize: '14px', fontWeight: 'bold'
                      }}
                      onClick={() => generate({ confirm_people: true })}
                    >
                      Confirm Human & Retry
                    </button>
                  </div>
                )}

                {/* Alcohol Compliance Button */}
                {images.validation.requires_compliance && (
                  <div style={{ marginTop: '16px', borderTop: '1px solid #ffcccc', paddingTop: '12px' }}>
                    <p style={{ color: '#cc0000', fontSize: '14px', marginBottom: '8px' }}>
                      <strong>Strict Compliance:</strong> Alcohol product detected. You must confirm to apply the mandatory Drinkaware warning.
                    </p>
                    <button
                      style={{
                        backgroundColor: '#333', color: 'white', border: 'none', padding: '8px 16px',
                        borderRadius: '4px', cursor: 'pointer', fontSize: '14px', fontWeight: 'bold'
                      }}
                      onClick={() => generate({ confirm_drinkaware: true })}
                    >
                      Apply Drinkaware & Retry
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* Warnings Feedback */}
            {images.validation && images.validation.warnings && images.validation.warnings.length > 0 && (
              <div style={{ ...styles.fullWidth, padding: '16px', backgroundColor: '#fffbe6', border: '1px solid #ffe58f', borderRadius: '8px', marginBottom: '20px' }}>
                <h4 style={{ color: '#d46b08', margin: '0 0 8px 0' }}>Compliance Warnings:</h4>
                <ul style={{ margin: 0, paddingLeft: '20px', color: '#d46b08' }}>
                  {images.validation.warnings.map((warn, i) => (
                    <li key={i}>{warn}</li>
                  ))}
                </ul>
              </div>
            )}

            {Object.entries(images)
              .filter(([k]) => k !== 'validation')
              .map(([fmt, data]) => {
                const imgSrc = typeof data === 'string' ? data : (data ? (data.png || data.jpg) : null);
                if (!imgSrc) return null;

                return (
                  <div key={fmt} style={styles.card}>
                    <h3 style={styles.cardTitle}>{fmt}</h3>
                    <img
                      src={`data:image/png;base64,${imgSrc}`}
                      style={styles.image}
                      alt={fmt}
                    />
                    <div style={{ display: 'flex', gap: '8px', justifyContent: 'center', marginTop: '10px' }}>
                      {typeof data === 'object' && data.png && (
                        <a
                          href={`data:image/png;base64,${data.png}`}
                          download={`creative_${fmt}.png`}
                          style={{ color: '#0070f3', fontSize: '13px', textDecoration: 'none', border: '1px solid #eee', padding: '4px 8px', borderRadius: '4px' }}
                        >
                          PNG
                        </a>
                      )}
                      {typeof data === 'object' && data.jpg && (
                        <a
                          href={`data:image/jpeg;base64,${data.jpg}`}
                          download={`creative_${fmt}.jpg`}
                          style={{ color: '#0070f3', fontSize: '13px', textDecoration: 'none', border: '1px solid #eee', padding: '4px 8px', borderRadius: '4px' }}
                        >
                          JPG
                        </a>
                      )}
                    </div>
                  </div>
                );
              })}
          </div>
        )}
      </div>
  );
}