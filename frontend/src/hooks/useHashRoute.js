import { useCallback, useEffect, useState } from "react";

const read = () => {
  const hash = window.location.hash.replace(/^#/, "");
  return hash.startsWith("/") ? hash : "/";
};

/**
 * Minimal hash router: `#/gallery`, `#/share/abc123`.
 * Shareable URLs without a server-side rewrite or a routing dependency.
 */
export function useHashRoute() {
  const [route, setRoute] = useState(read);

  useEffect(() => {
    const onChange = () => setRoute(read());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const navigate = useCallback((path) => {
    const next = path.startsWith("/") ? path : `/${path}`;
    if (window.location.hash !== `#${next}`) window.location.hash = next;
    else setRoute(next);
    window.scrollTo({ top: 0 });
  }, []);

  return [route, navigate];
}

export function matchRoute(route, pattern) {
  const r = route.split("/").filter(Boolean);
  const p = pattern.split("/").filter(Boolean);
  if (r.length !== p.length) return null;
  const params = {};
  for (let i = 0; i < p.length; i += 1) {
    if (p[i].startsWith(":")) params[p[i].slice(1)] = decodeURIComponent(r[i]);
    else if (p[i] !== r[i]) return null;
  }
  return params;
}
