import { useState } from "react";

import { useAuth } from "../auth/useAuth.js";
import { Banner, Button } from "../components/ui.jsx";
import styles from "../styles.js";

export default function Register({ navigate }) {
  const { register, login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    setLoading(true);
    try {
      await register(email, password);
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ minHeight: "calc(100vh - 120px)", display: "grid", placeItems: "center", padding: "40px 20px" }}>
      <div style={{ width: "100%", maxWidth: 400 }}>
        <h1 style={title}>Create account</h1>
        <p style={{ fontSize: 14, color: "var(--text-muted)", marginBottom: 32 }}>Store brand colours, keep every creative and run reviews with your team.</p>
        {error && <Banner tone="error" style={{ marginBottom: 20 }}>{error}</Banner>}
        <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 22 }}>
          <div>
            <label style={styles.label}>Email</label>
            <input id="register-email" style={styles.input} type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div>
            <label style={styles.label}>Password (8+ characters)</label>
            <input id="register-password" style={styles.input} type="password" autoComplete="new-password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} required />
          </div>
          <Button type="submit" loading={loading} style={{ width: "100%", padding: 14 }}>
            Create account
          </Button>
        </form>
        <p style={{ marginTop: 22, fontSize: 14, color: "var(--text-muted)", textAlign: "center" }}>
          Already registered?{" "}
          <button type="button" onClick={() => navigate("/login")} style={link}>
            Sign in
          </button>
        </p>
      </div>
    </div>
  );
}

const title = { fontFamily: "var(--font-display)", fontSize: 36, fontWeight: 700, letterSpacing: "0.04em", textTransform: "uppercase", marginBottom: 8 };
const link = { background: "none", border: "none", cursor: "pointer", color: "var(--text-primary)", fontWeight: 600, textDecoration: "underline", fontSize: 14, padding: 0 };
