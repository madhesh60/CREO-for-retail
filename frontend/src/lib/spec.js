/**
 * spec.js - pure helpers that turn the brief form into the API spec.
 * No React, no network: unit-tested in spec.test.js.
 */

export const EMPTY_FORM = {
  main_message: "",
  sub_message: "",
  cta_text: "",
  template: "Standard",
  background_mode: "auto", // auto -> mood gradient / Stable Diffusion, solid -> colour picker
  background_color: "#ffffff",
  tesco_tag: "",
  value_tile_type: "",
  value_tile_text: "",
  clubcard_price: "",
  regular_price: "",
  clubcard_date: "",
};

export const isClubcard = (form) => form.value_tile_type === "Clubcard Value Tile";
export const isWhiteTile = (form) => form.value_tile_type === "White Value Tile";
export const isLep = (form) => form.template === "LEP";

const clean = (value) => {
  if (value === undefined || value === null) return null;
  const text = String(value).trim();
  return text === "" || text === "None" ? null : text;
};

/**
 * Build the JSON spec the backend expects from the UI form state.
 * - Empty strings become null so the validator treats them as "not provided".
 * - The solid colour is only sent when the user chose it (LEP forces white).
 * - Confirmation flags (people / Drinkaware) are passed through untouched.
 */
export function buildSpec(form, { confirmPeople = false, confirmDrinkaware = false, formats = [] } = {}) {
  const lep = isLep(form);
  const solid = lep || form.background_mode === "solid";
  const spec = {
    main_message: clean(form.main_message),
    sub_message: clean(form.sub_message),
    cta_text: isClubcard(form) || lep ? null : clean(form.cta_text),
    template: lep ? "LEP" : "Standard",
    background_color: solid ? (lep ? "#FFFFFF" : clean(form.background_color)) : null,
    tesco_tag: lep ? "Selected stores. While stocks last." : clean(form.tesco_tag),
    value_tile_type: clean(form.value_tile_type),
    value_tile_text: isWhiteTile(form) ? clean(form.value_tile_text) : null,
    clubcard_price: isClubcard(form) ? clean(form.clubcard_price) : null,
    regular_price: isClubcard(form) ? clean(form.regular_price) : null,
    clubcard_date: isClubcard(form) ? clean(form.clubcard_date) : null,
  };
  if (confirmPeople) spec.confirm_people = true;
  if (confirmDrinkaware) spec.confirm_drinkaware = true;
  if (formats?.length) spec.formats = formats;
  return spec;
}

/** Word-boundary alcohol detection using the keyword list served by GET /rules. */
export function buildAlcoholRegex(keywords = []) {
  if (!keywords.length) return null;
  const escaped = keywords.map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s+"));
  return new RegExp(`(^|[^\\w])(${escaped.join("|")})(?![\\w])`, "i");
}

export function detectAlcohol(text, keywords) {
  const re = buildAlcoholRegex(keywords);
  return re ? re.test(text || "") : false;
}

/** Map the API error code prefix "[E002] ..." to {code, message}. */
export function splitErrorCode(message) {
  const match = /^\[([EW]\d{3})\]\s*(.*)$/.exec(message || "");
  return match ? { code: match[1], message: match[2] } : { code: null, message };
}

export const formatKb = (kb) => (kb == null ? "" : `${Math.round(kb)} KB`);

export const labelize = (key) =>
  String(key || "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());

/** Build a download for a base64 payload. */
export const dataUrl = (b64, mime = "image/png") => `data:${mime};base64,${b64}`;
