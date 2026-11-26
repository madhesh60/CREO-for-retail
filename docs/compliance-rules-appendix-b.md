# Tesco Banner Rules — Appendix B
> Full compliance rules for retail media creatives. Every rule marked **Hard Fail** means the banner is rejected automatically. No exceptions.

---

## How to read this file

- **Hard Fail** = banner is blocked, cannot be exported, must be fixed
- **Warning** = banner can still go through but the user must confirm first
- **Rule source** = where the rule comes from (Tesco guidelines or self-serve guidelines)

---

## 1. Alcohol Rules

| Rule Name | What it means | Strictness |
|---|---|---|
| Drinkaware lockup | Every alcohol ad must show the Drinkaware logo/text | Hard Fail |

### Full details — Drinkaware

- Every single alcohol campaign **must** include the Drinkaware lockup
- The Drinkaware text must have **enough contrast** against the background — meaning if the background is light, the text must be dark, and vice versa. You cannot have white text on a white background.
- The Drinkaware text can **only** be all-black or all-white. No colours allowed.
- Minimum height of the Drinkaware element is **20px**
- Exception for SAYS format only: minimum height is **12px**

**What this means in code:** When your CNN classifier detects alcohol, the Drinkaware lockup is mandatory. Check its colour contrast. Check its size. If either fails → Hard Fail.

---

## 2. Copy Rules (Text on the banner)

All of these are **Hard Fail**. If any of these types of text are detected in the headline or subhead, the banner is rejected immediately.

| Rule Name | What is NOT allowed | How to detect it |
|---|---|---|
| T&Cs | No terms and conditions of any kind | Detect asterisks (*), "terms apply", "T&Cs", "subject to" |
| Competitions | No competition language | Detect "win", "enter", "prize", "competition", "draw" |
| Sustainability claims | No green or eco claims | Detect "sustainable", "eco", "green", "carbon", "planet", "environment" |
| Charity partnerships | No charity mentions | Detect "charity", "donation", "proceeds go to", "supporting" |
| Price callouts | No prices, discounts or deals in copy text | Detect "£", "%", "off", "save", "deal", "discount", "half price" |
| Money-back guarantees | No refund promises | Detect "money back", "guarantee", "refund", "your money back" |
| Claims | No survey results or star ratings in headline/subhead | Detect asterisks, "voted", "rated", "survey says", "#1", "best" |

### Tesco Tags — the ONLY allowed tag text

The only words allowed in a Tesco tag are exactly these — nothing else:

```
Only at Tesco
Available at Tesco
Selected stores. While stocks last.
```

If a **Clubcard Price tile** is detected on the banner, the tag text must also include:

```
Available in selected stores. Clubcard/app required. Ends DD/MM
```

Where DD/MM is the actual end date entered by the user (for example 23/06).

**What this means in code:** Run a text check on all copy fields. If any banned word or phrase is found → Hard Fail immediately, do not generate the banner.

---

## 3. Design Rules

| Rule Name | What must be checked | Strictness |
|---|---|---|
| Value Tile | Position, size, font size, no overlaps | Hard Fail |
| CTA | Position, size, no overlaps | Hard Fail |
| Tesco Tags | Position, size, no content overlapping the tag | Hard Fail |

### Value Tile — full details

- Value tile types are: **New**, **White**, or **Clubcard**
- The position of the value tile is **fixed/predefined** — the user cannot move it
- **Nothing** can overlap the value tile — no text, no packshot, no logo, nothing
- **New tile:** fully predefined, cannot be edited at all
- **White tile:** predefined, but the price amount can be edited
- **Clubcard tile:** predefined, but the offer price AND regular price can be edited
- Clubcard tile design style is: **flat** (no gradients, no shadows)
- Font size inside the tile must match Tesco's predefined size — wrong font size = Hard Fail

**What this means in code:** After the banner is generated, use template matching to find the value tile. Check its position matches the expected coordinates. Check nothing overlaps its bounding box. If any of this fails → Hard Fail.

### CTA (Call to Action button) — full details

- No CTA is included on these banners (rule says "No CTA")
- But if a CTA somehow appears: wrong size or wrong position = Hard Fail
- Nothing can overlap a CTA

### Tesco Tag — full details

- Nothing can sit on top of the Tesco tag
- The tag must be the correct size
- The tag must be in the correct position
- If any of these are wrong → Hard Fail

---

## 4. Format Rules

| Rule Name | What format it applies to | What the rule says | Strictness |
|---|---|---|---|
| Social safe zone | Instagram Story and Facebook Story (9:16 ratio, 1080x1920px) | Top 200px and bottom 250px must be completely empty | Hard Fail |

### Social Safe Zone — full details

- This rule **only** applies to the 9:16 format (tall phone screen format — 1080 pixels wide, 1920 pixels tall)
- The **top 200 pixels** of the banner must have zero text, zero logos, zero value tiles, zero anything
- The **bottom 250 pixels** of the banner must have zero text, zero logos, zero value tiles, zero anything
- Why: Instagram and Facebook put their own buttons and username at the top and bottom. If you put content there, their buttons will cover it and users will never see it.

**What this means in code:** After generating the banner, crop out the top 200px strip and the bottom 250px strip. Scan those strips for any non-background pixels. If content is detected → Hard Fail → regenerate.

---

## 5. Media Rules (Images)

| Rule Name | What is checked | Strictness |
|---|---|---|
| Photography of people | Detect if any person or face appears in the uploaded images | Warning — user must confirm |

### People in images — full details

- If a person or face is detected in any uploaded image (packshot or background), the system must **stop and ask the user to confirm**
- The user must confirm that the person in the image is "integral to the campaign" — meaning they have the legal right to use that person's image
- This is NOT a hard fail — it is a warning that requires the user to click "I confirm"
- After the user confirms, the banner can continue

**What this means in code:** Use OpenCV's face detector (Haar cascade) on every uploaded image. If a face is found, pause generation and show a confirmation dialog to the user. Only continue if they confirm.

---

## 6. Accessibility Rules

| Rule Name | What is checked | Strictness |
|---|---|---|
| Minimum font size | All text must meet a minimum size depending on format | Hard Fail |
| Contrast | All text must pass WCAG AA contrast standard against its background | Hard Fail |

### Minimum font size — by format

| Format type | Minimum font size |
|---|---|
| Brand banners | 20px minimum |
| Checkout double density | 20px minimum |
| Social media banners | 20px minimum |
| Checkout single density | 10px minimum |
| SAYS format | 12px minimum |

**What this means in code:** After text is placed on the banner, measure every text element's font size in pixels. If any text is below the minimum for its format → Hard Fail.

### Contrast — WCAG AA standard

WCAG AA (Web Content Accessibility Guidelines, level AA) is an international standard for how readable text must be. Think of it like this — if you put dark grey text on a slightly lighter grey background, a person with low vision cannot read it. WCAG AA gives you a number that tells you if the contrast is strong enough.

- The required contrast ratio is **4.5:1** for normal text
- This means the text colour and background colour must be different enough that the ratio between their brightness is at least 4.5 to 1
- A ratio of 1:1 means same colour (impossible to read). A ratio of 21:1 means pure black on pure white (easiest to read).

**What this means in code:** For every piece of text on the banner, calculate the contrast ratio between the text colour and the background colour behind it using the WCAG formula. If the ratio is below 4.5 → Hard Fail.

---

## 7. Packshot Rules

| Rule Name | What is checked | Strictness |
|---|---|---|
| Packshot positioning | Packshot must be the closest element to the CTA | Hard Fail |
| Packshot safe zone | Minimum gap between packshot and CTA | Hard Fail |

### Packshot positioning — full details

- On onsite brand banners and checkout banners, the packshot (product image) must be the **closest element to the CTA button**
- No other element (logo, text, value tile) should be between the packshot and the CTA

### Packshot safe zone — minimum gap sizes

| Format | Minimum gap between packshot and CTA |
|---|---|
| Onsite brand banners | 24px minimum gap |
| Checkout double density | 24px minimum gap |
| Checkout single density | 12px minimum gap |

**What this means in code:** After layout is composed, measure the distance in pixels between the bottom edge of the packshot and the top edge of the CTA. If the gap is less than the minimum for that format → Hard Fail.

---

## 8. Quick Summary — All Hard Fails in one list

Use this as your checklist before exporting any banner:

```
COPY CHECKS (text on banner)
[ ] No T&Cs or asterisks in any text
[ ] No competition words (win, prize, enter)
[ ] No sustainability words (green, eco, sustainable)
[ ] No charity partnership text
[ ] No price mentions in copy (£, %, save, off, deal)
[ ] No money-back guarantee text
[ ] No claims or survey results
[ ] Tesco tag uses only approved text

DESIGN CHECKS
[ ] Value tile is in correct fixed position
[ ] Value tile is correct size
[ ] Value tile font size is correct
[ ] Nothing overlaps the value tile
[ ] Tesco tag is correct size and position
[ ] Nothing overlaps the Tesco tag

FORMAT CHECKS
[ ] For 9:16 banners: top 200px is completely empty
[ ] For 9:16 banners: bottom 250px is completely empty

ALCOHOL CHECKS (only if product is alcohol)
[ ] Drinkaware lockup is present
[ ] Drinkaware is black or white only
[ ] Drinkaware is minimum 20px height (12px for SAYS)
[ ] Drinkaware has sufficient contrast against background

ACCESSIBILITY CHECKS
[ ] All text is minimum 20px (or 10px/12px for relevant formats)
[ ] All text passes WCAG AA contrast ratio of 4.5:1

PACKSHOT CHECKS
[ ] Packshot is closest element to CTA
[ ] Gap between packshot and CTA meets minimum (24px or 12px)

MEDIA CHECKS
[ ] If person detected in image → user has confirmed usage rights
```

---

## 9. What each rule type means for your CV system

| Rule type | How your CV system checks it |
|---|---|
| Copy rules | Text extraction + banned word list matching |
| Safe zone | Crop top 200px and bottom 250px, scan for non-background pixels |
| Value tile overlap | Template matching to find tile, bounding box overlap check |
| Face detection | OpenCV Haar cascade on all uploaded images |
| Font size | Measure pixel height of each text element |
| Contrast | Calculate WCAG contrast ratio between text colour and background |
| Packshot gap | Measure pixel distance between packshot bounding box and CTA |
| Drinkaware | Triggered by CNN alcohol classifier, then check size and contrast |