import { useState } from 'react';
import { useAuth } from './AuthContext';
import styles from './styles';

export default function Register({ navigate }) {
  const { register, login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await register(email, password);
      await login(email, password);
      navigate('/');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ minHeight: 'calc(100vh - 65px)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '40px 20px' }}>
      <div style={{ width: '100%', maxWidth: '400px' }}>
        <h1 style={{ fontFamily: 'var(--font-display)', fontSize: '36px', fontWeight: 700, letterSpacing: '0.04em', textTransform: 'uppercase', marginBottom: '8px' }}>Create Account</h1>
        <p style={{ fontSize: '14px', color: 'var(--text-muted)', marginBottom: '40px' }}>Start generating compliant retail creatives</p>

        {error && (
          <div style={{ padding: '12px 16px', background: 'var(--error-bg)', border: '1px solid #FECACA', borderRadius: '6px', fontSize: '13px', color: 'var(--error)', marginBottom: '24px' }}>
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          <div>
            <label style={styles.label}>Email</label>
            <input
              id="register-email"
              style={styles.input}
              type="email"
              placeholder="name@example.com"
              value={email}
              onChange={e => setEmail(e.target.value)}
              required
            />
          </div>
          <div>
            <label style={styles.label}>Password</label>
            <input
              id="register-password"
              style={styles.input}
              type="password"
              placeholder="Create a strong password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              required
            />
          </div>
          <button id="register-submit" style={styles.button} type="submit" disabled={loading}>
            {loading ? 'Creating account...' : 'Create Account'}
          </button>
        </form>

        <p
          style={{ marginTop: '24px', fontSize: '14px', color: 'var(--text-muted)', textAlign: 'center', cursor: 'pointer' }}
          onClick={() => navigate('/login')}
        >
          Already have an account?{' '}
          <span style={{ color: 'var(--text-primary)', fontWeight: 600, borderBottom: '1px solid var(--text-primary)' }}>
            Sign In
          </span>
        </p>
      </div>
    </div>
  );
}
