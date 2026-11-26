import AuthProvider from "./auth/AuthProvider.jsx";
import { useAuth } from "./auth/useAuth.js";
import { matchRoute, useHashRoute } from "./hooks/useHashRoute.js";
import AIStudio from "./pages/AIStudio.jsx";
import Docs from "./pages/Docs.jsx";
import Gallery from "./pages/Gallery.jsx";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import Share from "./pages/Share.jsx";
import Workspace from "./pages/Workspace.jsx";
import styles from "./styles.js";

const NAV = [
  { path: "/", label: "Workspace" },
  { path: "/gallery", label: "Gallery" },
  { path: "/ai", label: "AI Studio" },
  { path: "/docs", label: "Rule guide" },
];

function Shell() {
  const [route, navigate] = useHashRoute();
  const { user, logout } = useAuth();

  const share = matchRoute(route, "/share/:id");
  let page;
  if (share) page = <Share batchId={share.id} />;
  else if (route === "/gallery") page = <Gallery navigate={navigate} />;
  else if (route === "/ai") page = <AIStudio />;
  else if (route === "/docs") page = <Docs />;
  else if (route === "/login") page = <Login navigate={navigate} />;
  else if (route === "/register") page = <Register navigate={navigate} />;
  else page = <Workspace navigate={navigate} />;

  const link = (path) => ({ ...styles.navLink, ...(route === path ? styles.navLinkActive : {}), background: "none", border: "none", borderBottom: route === path ? "1px solid var(--text-primary)" : "1px solid transparent" });

  return (
    <div style={styles.app}>
      <header style={styles.header}>
        <button type="button" onClick={() => navigate("/")} style={{ ...styles.navBrand, background: "none", border: "none" }} aria-label="CREO home">
          CREO
          <span style={{ fontFamily: "var(--font-body)", fontWeight: 500, fontSize: 11, letterSpacing: 0, textTransform: "none", color: "var(--text-muted)", marginLeft: 10 }}>
            AI retail creative studio
          </span>
        </button>

        <nav style={styles.nav} aria-label="Primary">
          {NAV.map((item) => (
            <button key={item.path} type="button" onClick={() => navigate(item.path)} style={link(item.path)}>
              {item.label}
            </button>
          ))}
        </nav>

        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          {user ? (
            <>
              <span style={{ fontSize: 13, color: "var(--text-muted)" }}>{user.email}</span>
              <button type="button" onClick={logout} style={{ ...styles.navCta, background: "transparent", color: "var(--text-primary)", border: "1px solid var(--border)" }}>
                Sign out
              </button>
            </>
          ) : (
            <button type="button" onClick={() => navigate("/login")} style={styles.navCta}>
              Sign in
            </button>
          )}
        </div>
      </header>

      <main>{page}</main>

      <footer style={{ textAlign: "center", padding: "28px 40px 40px", fontSize: 12, color: "var(--text-muted)" }}>
        CREO · compliance-first generative creative for retail media · every creative is verified by computer vision before export
      </footer>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  );
}
