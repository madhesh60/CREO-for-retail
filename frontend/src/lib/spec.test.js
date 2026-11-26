import { describe, expect, it } from "vitest";

import { EMPTY_FORM, buildSpec, detectAlcohol, formatKb, splitErrorCode } from "./spec.js";

describe("buildSpec", () => {
  it("nulls empty fields and drops the colour in auto mode", () => {
    const spec = buildSpec({ ...EMPTY_FORM, main_message: "  Taste  ", sub_message: "Care" });
    expect(spec.main_message).toBe("Taste");
    expect(spec.cta_text).toBeNull();
    expect(spec.background_color).toBeNull();
    expect(spec.template).toBe("Standard");
  });

  it("sends the chosen colour only in solid mode", () => {
    const spec = buildSpec({ ...EMPTY_FORM, background_mode: "solid", background_color: "#00539f" });
    expect(spec.background_color).toBe("#00539f");
  });

  it("forces white background, locked tag and no CTA for LEP", () => {
    const spec = buildSpec({ ...EMPTY_FORM, template: "LEP", cta_text: "Learn more", tesco_tag: "Only at Tesco" });
    expect(spec.background_color).toBe("#FFFFFF");
    expect(spec.tesco_tag).toBe("Selected stores. While stocks last.");
    expect(spec.cta_text).toBeNull();
  });

  it("strips the CTA and keeps Clubcard fields for the Clubcard tile", () => {
    const spec = buildSpec({
      ...EMPTY_FORM,
      cta_text: "Learn more",
      value_tile_type: "Clubcard Value Tile",
      clubcard_price: "£3.50",
      clubcard_date: "23/06",
    });
    expect(spec.cta_text).toBeNull();
    expect(spec.clubcard_price).toBe("£3.50");
    expect(spec.clubcard_date).toBe("23/06");
  });

  it("passes confirmation flags and formats through", () => {
    const spec = buildSpec(EMPTY_FORM, { confirmPeople: true, confirmDrinkaware: true, formats: ["facebook_feed"] });
    expect(spec.confirm_people).toBe(true);
    expect(spec.confirm_drinkaware).toBe(true);
    expect(spec.formats).toEqual(["facebook_feed"]);
  });
});

describe("helpers", () => {
  it("detects alcohol only on whole words", () => {
    const keywords = ["gin", "beer", "rum"];
    expect(detectAlcohol("Gin and tonic", keywords)).toBe(true);
    expect(detectAlcohol("Ginger beer", keywords)).toBe(true);
    expect(detectAlcohol("Apple crumble", keywords)).toBe(false);
    expect(detectAlcohol("Ginger ale", keywords)).toBe(false);
  });

  it("splits error codes", () => {
    expect(splitErrorCode("[E002] Forbidden term")).toEqual({ code: "E002", message: "Forbidden term" });
    expect(splitErrorCode("plain")).toEqual({ code: null, message: "plain" });
  });

  it("formats kilobytes", () => {
    expect(formatKb(391.3)).toBe("391 KB");
    expect(formatKb(null)).toBe("");
  });
});
