import { useState } from "react";
import { AuthProvider, useAuth } from "./AuthContext";
import Chat from "./Chat";
import AIgen from "./AIGen";
import Docs from "./Docs";
import Cloud from "./Cloud";
import Login from "./Login";
import Register from "./Register";
import styles from "./styles.js";

function AppContent() {
  const [currentRoute, setCurrentRoute] = useState('/');
  const { user, logout } = useAuth();

  const renderPage = () => {
    switch (currentRoute) {
      case '/':        return <Chat navigate={setCurrentRoute} />;
      case '/AIgen':   return <AIgen />;
      case '/docs':    return <Docs />;
      case '/cloud':   return <Cloud />;
      case '/login':   return <Login navigate={setCurrentRoute} />;
      case '/register':return <Register navigate={setCurrentRoute} />;
      default:         return <Chat navigate={setCurrentRoute} />;
    }
  };

  const link = (route) => ({
    ...styles.navLink,
    ...(currentRoute === route ? styles.navLinkActive : {}),
  });

  return (
    <div style={styles.app}>
      <header style={styles.header}>
        <span
          id="nav-brand"
          onClick={() => setCurrentRoute('/')}
          style={styles.navBrand}
        >
          CREO
        </span>

        <nav style={styles.nav}>
          <span id="nav-workspace" onClick={() => setCurrentRoute('/')} style={link('/')}>Workspace</span>
          <span id="nav-docs" onClick={() => setCurrentRoute('/docs')} style={link('/docs')}>Docs</span>
          <span id="nav-cloud" onClick={() => setCurrentRoute('/cloud')} style={link('/cloud')}>Cloud Gallery</span>
        </nav>

        <div style={{ display: 'flex', alignItems: 'center', gap: '20px' }}>
          {user ? (
            <>
              <span style={{ fontSize: '13px', color: 'var(--text-muted)' }}>{user.email}</span>
              <button
                id="nav-logout"
                onClick={logout}
                style={{ ...styles.navCta, background: 'transparent', color: 'var(--text-primary)', border: '1px solid var(--border)' }}
              >
                Sign Out
              </button>
            </>
          ) : (
            <button
              id="nav-signin"
              onClick={() => setCurrentRoute('/login')}
              style={styles.navCta}
            >
              Sign In
            </button>
          )}
        </div>
      </header>

      <main>
        {renderPage()}
      </main>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}