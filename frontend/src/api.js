/**
 * api.js - the single HTTP client for the CREO backend.
 *
 * Every component talks to the API through this module so the base URL,
 * auth header, error parsing and multipart encoding live in one place.
 */

export const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message, status, payload) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

async function parseError(res) {
  let payload = null;
  try {
    payload = await res.json();
  } catch {
    /* non-JSON error body */
  }
  let message = `Request failed (${res.status})`;
  if (payload?.detail) {
    message = Array.isArray(payload.detail)
      ? payload.detail.map((d) => d.msg || JSON.stringify(d)).join("; ")
      : String(payload.detail);
  }
  return new ApiError(message, res.status, payload);
}

async function request(path, { method = "GET", body, token, json = true, headers = {} } = {}) {
  const init = { method, headers: { ...headers } };
  if (token) init.headers.Authorization = `Bearer ${token}`;
  if (body instanceof FormData) {
    init.body = body;
  } else if (body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, init);
  } catch (err) {
    throw new ApiError(`Cannot reach the CREO API at ${API_BASE}. Is the backend running?`, 0, err);
  }
  if (!res.ok) throw await parseError(res);
  if (!json) return res;
  if (res.status === 204) return null;
  return res.json();
}

function form(fields) {
  const fd = new FormData();
  Object.entries(fields).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "") return;
    fd.append(key, value);
  });
  return fd;
}

function assetForm({ spec, products = [], logo, formats, extra = {} }) {
  const fd = form({ ...extra });
  if (spec) fd.append("spec", JSON.stringify(spec));
  const list = Array.isArray(products) ? products : [products];
  if (list[0]) fd.append("product_image", list[0]);
  if (list[1]) fd.append("product_image_2", list[1]);
  if (list[2]) fd.append("product_image_3", list[2]);
  if (logo) fd.append("logo_image", logo);
  if (formats?.length) fd.append("formats", formats.join(","));
  return fd;
}

function filenameFromDisposition(header, fallback) {
  const match = /filename="?([^";]+)"?/.exec(header || "");
  return match ? match[1] : fallback;
}

export const api = {
  // ── system ────────────────────────────────────────────────────────────────
  health: () => request("/health"),
  rules: () => request("/rules"),
  formats: () => request("/formats").then((r) => r.formats),
  metrics: () => request("/metrics"),

  // ── auth ──────────────────────────────────────────────────────────────────
  register: (email, password) => request("/register", { method: "POST", body: { email, password } }),
  login: (email, password) => request("/login", { method: "POST", body: { email, password } }),
  me: (token) => request("/users/me", { token }),

  // ── palette ───────────────────────────────────────────────────────────────
  colors: (token) => request("/colors", { token }),
  addColor: (token, color) => request("/colors", { method: "POST", token, body: { color } }),
  removeColor: (token, color) =>
    request(`/colors/${encodeURIComponent(color.replace("#", ""))}`, { method: "DELETE", token }),
  extractPalette: (file, k = 5) =>
    request("/extract-palette", { method: "POST", body: form({ image: file, k }) }),

  // ── creative intelligence ─────────────────────────────────────────────────
  complianceCheck: (spec) =>
    request("/compliance-check", { method: "POST", body: form({ spec: JSON.stringify(spec) }) }),
  suggestHeadlines: (category = "food", mood) =>
    request("/suggest-headlines", { method: "POST", body: form({ category, mood }) }),
  suggestFix: (text) => request("/suggest-fix", { method: "POST", body: form({ text }) }),
  cvAnalyze: (file) => request("/cv-analyze", { method: "POST", body: form({ image: file }) }),
  removeBg: async (file) => {
    const res = await request("/remove-bg", { method: "POST", body: form({ image: file }), json: false });
    return res.blob();
  },
  colorblindPreview: async (file, mode) => {
    const res = await request("/colorblind-preview", { method: "POST", body: form({ image: file, mode }), json: false });
    return URL.createObjectURL(await res.blob());
  },
  aiGenerate: async (prompt) => {
    const res = await request("/ai-generate", { method: "POST", body: form({ prompt }), json: false });
    return URL.createObjectURL(await res.blob());
  },

  // ── generation ────────────────────────────────────────────────────────────
  generateImages: ({ spec, products, logo, formats, token }) =>
    request("/generate-images", { method: "POST", token, body: assetForm({ spec, products, logo, formats }) }),
  generateVariations: ({ spec, products, logo, formats, n = 3 }) =>
    request("/generate-variations", {
      method: "POST",
      body: assetForm({ spec, products, logo, formats, extra: { n } }),
    }),
  autopilot: ({ products, logo, overrides, formats, token }) =>
    request("/autopilot", {
      method: "POST",
      token,
      body: assetForm({
        products,
        logo,
        formats,
        extra: overrides ? { overrides: JSON.stringify(overrides) } : {},
      }),
    }),
  campaignPack: async ({ spec, products, logo, formats }) => {
    const res = await request("/campaign-pack", {
      method: "POST",
      body: assetForm({ spec, products, logo, formats }),
      json: false,
    });
    const blob = await res.blob();
    return { blob, filename: filenameFromDisposition(res.headers.get("Content-Disposition"), "creo_campaign.zip") };
  },
  generatePaletteSet: ({ spec, products, logo, formats, token }) =>
    request("/generate-palette-set", { method: "POST", token, body: assetForm({ spec, products, logo, formats }) }),

  // ── gallery + review ──────────────────────────────────────────────────────
  cloudImages: (token) => request("/cloud-images", { token }),
  getBatch: (token, batchId) => request(`/gallery/${batchId}`, { token }),
  setBatchStatus: (token, batchId, status, note = "") =>
    request(`/gallery/${batchId}`, { method: "PATCH", token, body: { status, note } }),
  addBatchComment: (token, batchId, text) =>
    request(`/gallery/${batchId}/comments`, { method: "POST", token, body: { text } }),
  deleteBatch: (token, batchId) => request(`/gallery/${batchId}`, { method: "DELETE", token }),
  share: (batchId) => request(`/share/${batchId}`),
  shareComment: (batchId, author, text) =>
    request(`/share/${batchId}/comments`, { method: "POST", body: { author, text } }),
};

// Backwards-compatible named exports used by older components.
export const removeBgApi = api.removeBg;
export const generateAiImage = api.aiGenerate;
export const checkCompliance = api.complianceCheck;
export const suggestHeadlines = api.suggestHeadlines;

export default api;
