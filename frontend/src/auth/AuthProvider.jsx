import { useCallback, useEffect, useMemo, useState } from "react";

import { api } from "../api.js";
import { AuthContext } from "./authContext.js";

const TOKEN_KEY = "creo.token";

export default function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [user, setUser] = useState(null);
  const [failed, setFailed] = useState(false);

  // Derived: we are "loading" while a token exists but the profile has not resolved yet.
  const loading = Boolean(token) && user === null && !failed;

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setUser(null);
    setFailed(false);
  }, []);

  useEffect(() => {
    if (!token) return undefined;
    let cancelled = false;
    api
      .me(token)
      .then((data) => {
        if (!cancelled) setUser(data);
      })
      .catch((err) => {
        if (cancelled) return;
        // Expired/invalid token -> sign out. Backend offline -> keep token, stay anonymous.
        if (err?.status === 401) logout();
        else setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, [token, logout]);

  const login = useCallback(async (email, password) => {
    const data = await api.login(email, password);
    localStorage.setItem(TOKEN_KEY, data.access_token);
    setFailed(false);
    setUser(null);
    setToken(data.access_token);
  }, []);

  const register = useCallback(async (email, password) => {
    await api.register(email, password);
  }, []);

  const addColor = useCallback(
    async (color) => {
      if (!token) return;
      const data = await api.addColor(token, color);
      setUser((u) => (u ? { ...u, colors: data.colors } : u));
    },
    [token],
  );

  const removeColor = useCallback(
    async (color) => {
      if (!token) return;
      const data = await api.removeColor(token, color);
      setUser((u) => (u ? { ...u, colors: data.colors } : u));
    },
    [token],
  );

  const value = useMemo(
    () => ({ user, token, loading, login, register, logout, addColor, removeColor }),
    [user, token, loading, login, register, logout, addColor, removeColor],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
