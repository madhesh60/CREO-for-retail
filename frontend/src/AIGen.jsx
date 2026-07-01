import { useState } from 'react';
import { generateAiImage } from './api.js';
import styles from './styles.js';

export default function AIgen() {
  const [headline, setHeadline] = useState('');
  const [productName, setProductName] = useState('');
  const [imageUrl, setImageUrl] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleGenerate = async () => {
    if (!headline) return;
    setLoading(true);
    setError('');
    setImageUrl(null);
    try {
      const fullPrompt = `${headline}. Product: ${productName}. High quality commercial product photography. Award-winning product shot.`;
      const url = await generateAiImage(fullPrompt);
      setImageUrl(url);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: '720px', margin: '0 auto', padding: '60px 40px' }}>
      <h1 style={{ fontFamily: 'var(--font-display)', fontSize: '40px', fontWeight: 700, letterSpacing: '0.04em', textTransform: 'uppercase', marginBottom: '8px' }}>AI Concept Generator</h1>
      <p style={{ fontSize: '15px', color: 'var(--text-muted)', marginBottom: '48px' }}>
        Generate commercial product concepts from a headline and product name.
      </p>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '28px', marginBottom: '32px' }}>
        <div>
          <label style={styles.label}>Headline / Ad Copy</label>
          <input
            id="aigen-headline"
            type="text"
            placeholder="e.g. Experience the freshness of nature"
            value={headline}
            onChange={e => setHeadline(e.target.value)}
            style={styles.input}
          />
        </div>
        <div>
          <label style={styles.label}>Product Name</label>
          <input
            id="aigen-product"
            type="text"
            placeholder="e.g. Luxury Shampoo Bottle"
            value={productName}
            onChange={e => setProductName(e.target.value)}
            style={styles.input}
          />
        </div>
        <button
          id="aigen-generate"
          onClick={handleGenerate}
          style={styles.button}
          disabled={loading || !headline}
        >
          {loading ? 'Generating...' : 'Generate AI Image'}
        </button>
      </div>

      {error && (
        <div style={{ padding: '12px 16px', background: 'var(--error-bg)', border: '1px solid #FECACA', borderRadius: '6px', fontSize: '13px', color: 'var(--error)', marginBottom: '24px' }}>
          {error}
        </div>
      )}

      {imageUrl && (
        <div style={{ borderRadius: '10px', overflow: 'hidden', border: '1px solid var(--border)' }}>
          <img src={imageUrl} alt="Generated Concept" style={{ width: '100%', display: 'block' }} />
          <div style={{ padding: '14px 16px', background: 'var(--surface)', fontSize: '12px', color: 'var(--text-muted)', borderTop: '1px solid var(--border)' }}>
            AI generated concept. For reference only.
          </div>
        </div>
      )}
    </div>
  );
}