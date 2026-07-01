import { useEffect, useState } from "react";
import { useAuth } from "./AuthContext";
import styles from "./styles.js";

export default function Cloud() {
  const { token, user } = useAuth();
  const [images, setImages] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (token) fetchImages();
  }, [token]);

  const fetchImages = async () => {
    setLoading(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/cloud-images", {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (res.ok) setImages(await res.json());
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  if (!user) {
    return (
      <div style={{ minHeight: 'calc(100vh - 65px)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ textAlign: 'center' }}>
          <p style={{ fontSize: '28px', fontWeight: 800, marginBottom: '8px', letterSpacing: '-0.02em' }}>Cloud Gallery</p>
          <p style={{ fontSize: '14px', color: 'var(--text-muted)' }}>Sign in to view your saved campaigns.</p>
        </div>
      </div>
    );
  }

  const batchedImages = images.reduce((acc, img) => {
    const batchId = img.batch_id || 'legacy';
    if (!acc[batchId]) {
      acc[batchId] = { color: img.color, timestamp: img.created_at || '', items: [] };
    }
    acc[batchId].items.push(img);
    return acc;
  }, {});

  const sortedBatches = Object.entries(batchedImages).reverse();

  return (
    <div style={{ maxWidth: '1200px', margin: '0 auto', padding: '60px 40px' }}>
      <h1 style={{ fontFamily: 'var(--font-display)', fontSize: '40px', fontWeight: 700, letterSpacing: '0.04em', textTransform: 'uppercase', marginBottom: '6px' }}>Cloud Gallery</h1>
      <p style={{ fontSize: '14px', color: 'var(--text-muted)', marginBottom: '48px' }}>
        Your generated campaigns, organised by session.
      </p>

      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: '80px' }}>
          <div className="spinner" style={{ width: '24px', height: '24px', border: '2px solid var(--border)', borderTop: '2px solid var(--text-primary)', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '48px' }}>
          {sortedBatches.map(([batchId, group]) => (
            <div key={batchId}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '20px', paddingBottom: '12px', borderBottom: '1px solid var(--border)' }}>
                <div style={{ width: '14px', height: '14px', borderRadius: '50%', backgroundColor: group.color, border: '1px solid var(--border)' }} />
                <p style={{ fontFamily: 'var(--font-heading)', fontSize: '16px', fontWeight: 600, fontStyle: 'italic', color: 'var(--text-primary)', margin: 0 }}>
                  Campaign {group.color}
                </p>
                {group.timestamp && (
                  <p style={{ fontSize: '12px', color: 'var(--text-muted)', margin: 0 }}>{group.timestamp}</p>
                )}
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '20px' }}>
                {group.items.map((img) => {
                  const displayUrl = img.urls ? (img.urls.png || img.urls.jpg) : img.url;
                  return (
                    <div key={img._id} style={styles.card}>
                      <p style={styles.cardTitle}>{img.format}</p>
                      <img
                        src={displayUrl}
                        style={{ ...styles.image, maxHeight: '260px', objectFit: 'contain' }}
                        alt="Generated Creative"
                      />
                      <div style={{ display: 'flex', gap: '8px', marginTop: '14px', flexWrap: 'wrap' }}>
                        {img.urls?.png ? (
                          <a href={img.urls.png} download={`${batchId}_${img.format}.png`} style={{ fontSize: '12px', color: 'var(--text-secondary)', border: '1px solid var(--border)', padding: '5px 14px', borderRadius: '100px', fontWeight: 500 }}>
                            PNG
                          </a>
                        ) : (
                          <a href={displayUrl} download={`${batchId}_${img.format}.png`} style={{ fontSize: '12px', color: 'var(--text-secondary)', border: '1px solid var(--border)', padding: '5px 14px', borderRadius: '100px', fontWeight: 500 }}>
                            PNG
                          </a>
                        )}
                        {img.urls?.jpg && (
                          <a href={img.urls.jpg} download={`${batchId}_${img.format}.jpg`} style={{ fontSize: '12px', color: 'var(--text-secondary)', border: '1px solid var(--border)', padding: '5px 14px', borderRadius: '100px', fontWeight: 500 }}>
                            JPG
                          </a>
                        )}
                        <button
                          onClick={async () => {
                            const url = img.urls?.png || displayUrl;
                            if (!url) return;
                            try {
                              const blob = await (await fetch(url)).blob();
                              const file = new File([blob], `${img.format}.png`, { type: blob.type });
                              if (navigator.canShare?.({ files: [file] })) {
                                navigator.share({ files: [file], title: 'Creative' });
                              } else {
                                alert("Sharing not supported on this device.");
                              }
                            } catch (e) { console.error(e); }
                          }}
                          style={{ fontSize: '12px', color: 'var(--text-secondary)', border: '1px solid var(--border)', padding: '5px 14px', borderRadius: '100px', fontWeight: 500, background: 'transparent', cursor: 'pointer' }}
                        >
                          Share
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}

          {images.length === 0 && (
            <p style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '60px 0', fontSize: '14px' }}>
              No campaigns found. Start creating.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
