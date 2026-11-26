"""
composer.py - Layout composition engine.

Places logo, packshot group, value tile / CTA, headline, subhead, Tesco tag,
Clubcard disclaimer and the Drinkaware lock-up on a background while honouring
the Appendix B layout rules: fixed safe zones, minimum font sizes, WCAG AA
contrast (with automatic text backing when the background is busy), flat
Clubcard tiles and a black/white Drinkaware lock-up chosen by contrast.

`compose_creative` returns the canvas plus `layout_meta` (bounding boxes and
font sizes) so validator.py can independently verify the result with CV.
"""

import logging
import os
import urllib.request
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from background_removal import remove_bg
from compliance_rules import (
    ALCOHOL_RULES,
    LEP_TEMPLATE_RULES,
    SAFE_ZONES,
    contains_alcohol_keyword,
    min_font_size_for,
)

logger = logging.getLogger(__name__)

# --- ASSETS SETUP ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONTS_DIR = os.path.join(BASE_DIR, "assets", "fonts")
os.makedirs(FONTS_DIR, exist_ok=True)

FONT_URLS = {
    "Montserrat-Bold.ttf": "https://github.com/JulietaUla/Montserrat/raw/master/fonts/ttf/Montserrat-Bold.ttf",
    "Montserrat-Regular.ttf": "https://github.com/JulietaUla/Montserrat/raw/master/fonts/ttf/Montserrat-Regular.ttf",
    "Montserrat-SemiBold.ttf": "https://github.com/JulietaUla/Montserrat/raw/master/fonts/ttf/Montserrat-SemiBold.ttf",
    "PlayfairDisplay-Bold.ttf": "https://raw.githubusercontent.com/stonith404/gradely2/master/assets/fonts/PlayfairDisplay-Bold.ttf",
}


@lru_cache(maxsize=256)
def load_font(font_name, size):
    """Load a bundled font at `size` px (cached). Downloads once if missing, then falls back."""
    size = max(1, int(size))
    path = os.path.join(FONTS_DIR, font_name)
    if not os.path.exists(path):
        url = FONT_URLS.get(font_name)
        if url:
            try:
                logger.info("Downloading font %s", font_name)
                req = urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
                )
                if not url.startswith("https://"):
                    raise ValueError("font downloads must use https")
                with urllib.request.urlopen(req) as response, open(path, "wb") as out_file:  # nosec B310 - https only, constant URLs
                    out_file.write(response.read())
            except Exception as e:
                logger.warning("Font download failed for %s: %s", font_name, e)

    try:
        return ImageFont.truetype(path, size)
    except OSError:
        # Fallback to system fonts before defaulting to bitmap
        for sys_font in ["arial.ttf", "LiberationSans-Regular.ttf"]:
            try:
                return ImageFont.truetype(sys_font, size)
            except OSError:
                pass
        return ImageFont.load_default()


def add_shadow(img, offset=(0, 10), blur_radius=15, shadow_color=(0, 0, 0, 80)):
    """Simple aesthetic shadow for floating objects."""
    w, h = img.size
    padding = blur_radius * 2

    shadow_layer = Image.new("RGBA", (w + padding, h + padding), (0, 0, 0, 0))
    solid_shadow = Image.new("RGBA", img.size, shadow_color)
    solid_shadow.putalpha(img.split()[-1])

    shadow_layer.paste(solid_shadow, (padding // 2 + offset[0], padding // 2 + offset[1]))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(blur_radius))

    return shadow_layer, padding // 2


def create_product_group(products, gap=15, clean=True):
    """
    Merge 1-3 product images into one horizontal group.
    - Removes backgrounds (unless the caller already did: clean=False).
    - Resizes to a common height and concatenates with spacing.
    """
    cleaned_products = [remove_bg(p) if clean else p.convert("RGBA") for p in products]
    if not cleaned_products:
        return None

    ref_h = max(p.height for p in cleaned_products)

    resized_products = []
    for p in cleaned_products:
        aspect = p.width / p.height
        new_w = int(ref_h * aspect)
        resized_products.append(p.resize((new_w, ref_h), Image.Resampling.LANCZOS))

    total_w = sum(p.width for p in resized_products) + (gap * (len(resized_products) - 1))

    group_img = Image.new("RGBA", (total_w, ref_h), (0, 0, 0, 0))

    current_x = 0
    for p in resized_products:
        group_img.paste(p, (current_x, 0), p)
        current_x += p.width + gap

    return group_img


def wrap_text_width(text, font, max_width, draw_obj):
    """
    Splits text into lines that do not exceed max_width.
    """
    words = text.split()
    lines = []
    current_line = []
    for word in words:
        test_line = " ".join(current_line + [word]) if current_line else word
        try:
            bbox = draw_obj.textbbox((0, 0), test_line, font=font)
            line_w = bbox[2] - bbox[0]
        except Exception:
            try:
                line_w = font.getsize(test_line)[0]
            except Exception:
                line_w = len(test_line) * (font.size // 2)
        if line_w <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(" ".join(current_line))
                current_line = [word]
            else:
                lines.append(word)
    if current_line:
        lines.append(" ".join(current_line))
    return lines


def srgb_luminance(rgb):
    vals = [c / 255.0 for c in rgb]
    vals = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in vals]
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast_ratio(c1, c2):
    l1, l2 = srgb_luminance(c1), srgb_luminance(c2)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def get_box_bg_average(canvas, box):
    try:
        W, H = canvas.size
        x1, y1, x2, y2 = [int(v) for v in box]
        x1 = max(0, min(x1, W - 1))
        y1 = max(0, min(y1, H - 1))
        x2 = max(x1 + 1, min(x2, W))
        y2 = max(y1 + 1, min(y2, H))
        region = canvas.crop((x1, y1, x2, y2))
        return region.resize((1, 1)).getpixel((0, 0))[:3]
    except Exception:
        return (255, 255, 255)


def draw_backing_if_needed(canvas, draw, box, text_color, padding=12, opacity=170):
    """
    Checks the contrast of the region under the box. If it is < 4.5:1,
    draws a semi-transparent rounded rectangle background behind the text.
    """
    try:
        W, H = canvas.size
        x1, y1, x2, y2 = [int(v) for v in box]
        x1 = max(0, min(x1, W - 1))
        y1 = max(0, min(y1, H - 1))
        x2 = max(x1 + 1, min(x2, W))
        y2 = max(y1 + 1, min(y2, H))

        avg = get_box_bg_average(canvas, (x1, y1, x2, y2))
        cr = contrast_ratio(avg, text_color)

        if cr < 4.5:
            # Let's see if the alternative color has better contrast and meets 4.5
            alt_color = (245, 245, 250) if text_color == (0, 83, 159) else (0, 83, 159)
            alt_cr = contrast_ratio(avg, alt_color)
            if alt_cr >= 4.5:
                # We can just use the alternative color for this block! No backing strip needed!
                return canvas, draw, alt_color

            # Neither is compliant, draw a high-opacity backing strip
            bx1 = max(0, x1 - padding)
            by1 = max(0, y1 - padding)
            bx2 = min(W, x2 + padding)
            by2 = min(H, y2 + padding)

            if sum(text_color) / 3 > 128:
                backing_color = (0, 0, 0, opacity)  # Dark backing for light text
            else:
                backing_color = (255, 255, 255, opacity)  # Light backing for dark text

            backing_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            backing_draw = ImageDraw.Draw(backing_layer)
            backing_draw.rounded_rectangle([bx1, by1, bx2, by2], radius=10, fill=backing_color)
            canvas = Image.alpha_composite(canvas.convert("RGBA"), backing_layer)
            draw = ImageDraw.Draw(canvas)
    except Exception as e:
        logger.warning("Text backing could not be drawn: %s", e)
    return canvas, draw, text_color


def drinkaware_colour(canvas, box):
    """Drinkaware may only be black or white: pick whichever has more contrast with the backdrop."""
    avg = get_box_bg_average(canvas, box)
    return (
        "black"
        if contrast_ratio(avg, (0, 0, 0)) >= contrast_ratio(avg, (255, 255, 255))
        else "white"
    )


def compose_creative(bg, products, logo, spec, fmt, clean_products=True):
    """
    Tesco-compliant composer modelled on the reference creative:
    - Background: minimal gradient / solid colour supplied by the caller.
    - Visual order: product is the visual centre, value tile to its left.
    - Typography: large bold headline (~7-11% of canvas height), never below the
      format minimum font size.
    - Logo: prominent at the top (~18% of width).
    Returns (canvas, layout_meta).
    """
    W, H = bg.size
    canvas = bg.copy().convert("RGBA")
    draw = ImageDraw.Draw(canvas)

    MIN_FONT = min_font_size_for(fmt)
    font_sizes = {}

    # Initialize text boxes for contrast checker
    headline_box = None
    subhead_box = None
    tag_box = None
    disclaimer_box = None
    lockup_box = None

    if isinstance(products, Image.Image):
        products = [products]

    # --- 0. CONTEXT & PRE-GENERATION ---
    full_text = f"{spec.get('main_message') or ''} {spec.get('sub_message') or ''}".lower()
    is_alcohol = bool(spec.get("is_alcohol", False)) or contains_alcohol_keyword(full_text)
    is_LEP = spec.get("template") == "LEP"
    tile_type = spec.get("value_tile_type")

    # Colors - Brand compliance with WCAG AA contrast guarantee
    if is_LEP:
        canvas = Image.new("RGBA", (W, H), LEP_TEMPLATE_RULES["background_color"])
        draw = ImageDraw.Draw(canvas)
        text_color = LEP_TEMPLATE_RULES["font_color"]
    else:
        # Sample actual background color (average of center region for accuracy)
        try:
            avg_color = canvas.resize((1, 1)).getpixel((0, 0))[:3]
        except Exception:
            avg_color = (255, 255, 255)

        tesco_blue = (0, 83, 159)
        near_white = (245, 245, 250)

        cr_blue = contrast_ratio(avg_color, tesco_blue)
        cr_white = contrast_ratio(avg_color, near_white)

        # Prefer Tesco blue (brand color) if it meets WCAG AA
        if cr_blue >= 4.5:
            text_color = tesco_blue
        elif cr_white >= 4.5:
            text_color = near_white
        else:
            # Neither meets 4.5:1 - pick the better one; draw_backing_if_needed adds a backing strip
            text_color = tesco_blue if cr_blue >= cr_white else near_white

    # --- 1. STRICT SAFE ZONES ---
    safe_top = 50
    safe_bottom = 50

    if fmt == "instagram_story":
        safe_top = 200
        safe_bottom = 250
    else:
        sz = SAFE_ZONES.get(fmt, {"top": 50, "bottom": 50})
        safe_top = sz.get("top", 50)
        safe_bottom = sz.get("bottom", 50)

    # Content margin: an extra buffer INSIDE the safe boundary so that text
    # backing strips (which extend ~14px past their box) and anti-alias fringes
    # never bleed into the sacred safe zone. Story zones are Hard Fail if touched.
    CONTENT_MARGIN = 22 if fmt == "instagram_story" else 8

    current_top_y = safe_top + CONTENT_MARGIN
    current_bottom_y = H - safe_bottom - CONTENT_MARGIN

    # --- 2. TOP AREA (Logo — prominently sized like contextImg) ---
    # contextImg shows logo at ~18% of canvas width — much larger than before
    logo_target_w = int(W * 0.18)
    scale_l = logo_target_w / max(1, logo.width)
    logo_h = int(logo.height * scale_l)
    logo_resized = logo.resize((logo_target_w, logo_h), Image.Resampling.LANCZOS)

    logo_x = (W - logo_target_w) // 2
    logo_y = current_top_y + 10
    canvas.paste(logo_resized, (logo_x, logo_y), logo_resized)

    current_top_y = logo_y + logo_h + 25

    # --- 3. DETERMINE SIDEKICK (Value Badge - Left Side of Product) ---
    side_element = None
    side_w, side_h = 0, 0
    gap = 30

    if tile_type == "Clubcard Value Tile":
        side_element = "Clubcard"
        side_w = int(W * 0.25)
        side_h = side_w  # Circular Badge
    elif tile_type == "New":
        side_element = "New"
        side_w = int(W * 0.22)
        side_h = side_w  # Circular Badge
    elif tile_type == "White Value Tile":
        side_element = "WhiteTile"
        side_w = int(W * 0.22)
        side_h = side_w  # Circular Badge
    elif spec.get("cta_text") and not is_alcohol:
        side_element = "CTA"
        cta_txt = (spec.get("cta_text") or "LEARN MORE").upper()
        est_fs = max(MIN_FONT, int(H * 0.035))
        f_cta = load_font("Montserrat-Bold.ttf", est_fs)
        bbox_c = draw.textbbox((0, 0), cta_txt, font=f_cta)
        txt_w = bbox_c[2] - bbox_c[0]
        side_w = txt_w + 50
        side_h = int(est_fs * 2.5)

    # --- 4. FORMAT-SPECIFIC COMPOSITION ---
    is_landscape = fmt == "landscape_banner"

    # Pre-render Product Group to get size
    product = create_product_group(products, clean=clean_products)
    p_ratio = product.width / product.height

    # Setup Drinkaware lock-up details (colour is decided per placement by contrast)
    min_dh = ALCOHOL_RULES.get("lockup_min_height", 20)
    alcohol_h = max(min_dh, int(H * 0.07))
    dw_fs = max(MIN_FONT, int(alcohol_h * 0.45))
    font_dw = load_font("Montserrat-Bold.ttf", dw_fs)

    if is_landscape:
        # ── LANDSCAPE LAYOUT (1200x628) ──
        # contextImg reference: Product centered, large text on right

        # A. Bottom details
        if is_alcohol:
            lockup_y = H - safe_bottom - alcohol_h
            lockup_box = (int(W * 0.05), int(lockup_y), int(W * 0.95), int(lockup_y + alcohol_h))
            dw_color = drinkaware_colour(canvas, lockup_box)
            draw.line([(W * 0.05, lockup_y), (W * 0.95, lockup_y)], fill=dw_color, width=2)
            draw.text(
                (W * 0.95, lockup_y + alcohol_h // 2),
                "drinkaware.co.uk",
                anchor="rm",
                fill=dw_color,
                font=font_dw,
            )
            font_sizes["drinkaware"] = dw_fs
            current_bottom_y = lockup_y - 15

        # B. Tesco Tag (Bottom Left) — larger readable text
        tesco_tag = spec.get("tesco_tag")
        if tesco_tag and tesco_tag != "None":
            tag_fs = max(MIN_FONT, int(H * 0.032))
            font_tag = load_font("Montserrat-Regular.ttf", tag_fs)
            font_sizes["tesco_tag"] = tag_fs
            bbox = draw.textbbox((0, 0), tesco_tag, font=font_tag)
            tag_w = bbox[2] - bbox[0]
            tag_h = bbox[3] - bbox[1]

            tag_x = int(W * 0.04)
            tag_y = current_bottom_y - tag_h - 10
            tag_box = (tag_x, tag_y, tag_x + tag_w, tag_y + tag_h)
            draw.text((tag_x, tag_y), tesco_tag, fill=text_color, font=font_tag)
            current_bottom_y = tag_y - 10

        # C. Sizing Viewport
        vp_bottom = current_bottom_y - 20
        vp_height = vp_bottom - current_top_y
        band_center = current_top_y + (vp_height // 2)

        target_h = int(vp_height * 0.88)
        calc_pw = int(target_h * p_ratio)

        # The value tile / CTA must fit inside the content band, otherwise a tall
        # badge would climb into the logo row (a Hard Fail the CV check would catch).
        if side_element:
            max_side = max(40, int(vp_height * 0.92))
            if side_h > max_side:
                if side_element == "CTA":
                    side_h = max_side
                else:
                    side_w = side_h = max_side

        # Layout: [Badge] [Product] | [Text Area]
        # Product+badge in left 55%, text in right 45%
        safe_margin_x = int(W * 0.04)
        text_area_pct = 0.40  # 40% of width for text
        product_area_pct = 1.0 - text_area_pct

        product_center_x = int(W * product_area_pct * 0.55)

        # Constrain product to fit in left region
        max_product_w = int(W * product_area_pct * 0.50)
        if calc_pw > max_product_w:
            calc_pw = max_product_w
            target_h = int(calc_pw / p_ratio)

        # If side element, shift product right to make space
        if side_element:
            total_group_w = side_w + gap + calc_pw
            group_start_x = product_center_x - total_group_w // 2
            if group_start_x < safe_margin_x:
                group_start_x = safe_margin_x
            px = group_start_x + side_w + gap
        else:
            px = product_center_x - calc_pw // 2

        py = band_center - (target_h // 2)

        # D. Place Product
        product_resized = product.resize((calc_pw, target_h), Image.Resampling.LANCZOS)
        prod_shadow, shadow_offset = add_shadow(product_resized, blur_radius=20, offset=(0, 15))
        canvas.paste(prod_shadow, (px - shadow_offset, py - shadow_offset), prod_shadow)
        canvas.paste(product_resized, (px, py), product_resized)

        # E. Place Sidekick (Badge) on the LEFT
        sx, sy = 0, 0
        if side_element:
            sx = px - gap - side_w
            sy = band_center - (side_h // 2)

        # F. Text stack on the RIGHT — LARGE, bold, commanding
        tx = int(W * product_area_pct) + int(W * 0.03)
        tx_max = W - safe_margin_x
        tw = tx_max - tx

        headline_text = (spec.get("main_message") or "Headline").upper()
        sub_text = spec.get("sub_message") or ""

        # LARGE headline: 10% of height minimum — matches contextImg proportions
        fs_main = max(40, int(H * 0.11))
        font_main = load_font("Montserrat-Bold.ttf", fs_main)
        font_sizes["headline"] = fs_main

        # Substantial subhead: 5% of height
        fs_sub = max(22, MIN_FONT, int(H * 0.055))
        font_sub = load_font("Montserrat-SemiBold.ttf", fs_sub)
        if sub_text:
            font_sizes["subhead"] = fs_sub

        headline_lines = wrap_text_width(headline_text, font_main, tw, draw)
        sub_lines = wrap_text_width(sub_text, font_sub, tw, draw) if sub_text else []
        disc_lines = []

        if tile_type == "Clubcard Value Tile":
            c_date = spec.get("clubcard_date") or "ends date"
            disclaimer = f"Available in selected stores. Clubcard/app required. Ends {c_date}"
            disc_fs = max(MIN_FONT, int(H * 0.025))
            font_disc = load_font("Montserrat-Regular.ttf", disc_fs)
            font_sizes["clubcard_disclaimer"] = disc_fs
            disc_lines = wrap_text_width(disclaimer, font_disc, tw, draw)

        line_h_main = (
            draw.textbbox((0, 0), "Hg", font=font_main)[3]
            - draw.textbbox((0, 0), "Hg", font=font_main)[1]
            + 6
        )
        total_h_main = line_h_main * len(headline_lines)

        line_h_sub = (
            draw.textbbox((0, 0), "Hg", font=font_sub)[3]
            - draw.textbbox((0, 0), "Hg", font=font_sub)[1]
            + 5
        )
        total_h_sub = line_h_sub * len(sub_lines) if sub_lines else 0

        line_h_disc = (
            draw.textbbox((0, 0), "Hg", font=font_disc)[3]
            - draw.textbbox((0, 0), "Hg", font=font_disc)[1]
            + 3
            if disc_lines
            else 0
        )
        total_h_disc = line_h_disc * len(disc_lines) if disc_lines else 0

        total_text_h = (
            total_h_main
            + (20 if sub_lines else 0)
            + total_h_sub
            + (20 if disc_lines else 0)
            + total_h_disc
        )

        curr_y = band_center - (total_text_h // 2)

        # Dynamic local contrast check and backing injection
        canvas, draw, local_text_color = draw_backing_if_needed(
            canvas,
            draw,
            (tx, curr_y, tx_max, curr_y + total_text_h),
            text_color,
            padding=12,
            opacity=170,
        )

        # Draw Headline
        headline_box = (tx, curr_y, tx_max, curr_y + total_h_main)
        for line in headline_lines:
            draw.text((tx, curr_y), line, fill=local_text_color, font=font_main)
            curr_y += line_h_main

        # Draw Subhead
        if sub_lines:
            curr_y += 20
            subhead_box = (tx, curr_y, tx_max, curr_y + total_h_sub)
            for line in sub_lines:
                draw.text((tx, curr_y), line, fill=local_text_color, font=font_sub)
                curr_y += line_h_sub

        # Draw Disclaimer
        if disc_lines:
            curr_y += 20
            disclaimer_box = (tx, curr_y, tx_max, curr_y + total_h_disc)
            for line in disc_lines:
                draw.text((tx, curr_y), line, fill=local_text_color, font=font_disc)
                curr_y += line_h_disc

    else:
        # ── SQUARE & STORY LAYOUT ──
        # Stack text at the bottom, visual elements in center

        # Track bottom of the main text stack (above alcohol warning if present).
        # Use the margin-adjusted bottom so the backing strip's padding (~14px)
        # never bleeds into the safe zone.
        text_stack_bottom = H - safe_bottom - CONTENT_MARGIN

        # A. Drinkaware warning (always drawn directly at bottom)
        if is_alcohol:
            lockup_y = current_bottom_y - alcohol_h
            lockup_box = (int(W * 0.05), int(lockup_y), int(W * 0.95), int(lockup_y + alcohol_h))
            dw_color = drinkaware_colour(canvas, lockup_box)
            draw.line([(W * 0.05, lockup_y), (W * 0.95, lockup_y)], fill=dw_color, width=2)
            draw.text(
                (W // 2, lockup_y + alcohol_h // 2),
                "drinkaware.co.uk",
                anchor="mm",
                fill=dw_color,
                font=font_dw,
            )
            font_sizes["drinkaware"] = dw_fs
            current_bottom_y = lockup_y - 15
            text_stack_bottom = lockup_y - 15

        # B. Measure Tesco Tag
        tesco_tag = spec.get("tesco_tag")
        tag_data = None
        if tesco_tag and tesco_tag != "None":
            tag_fs = max(MIN_FONT, int(H * 0.028))
            font_tag = load_font("Montserrat-Regular.ttf", tag_fs)
            font_sizes["tesco_tag"] = tag_fs
            bbox = draw.textbbox((0, 0), tesco_tag, font=font_tag)
            tag_w = bbox[2] - bbox[0]
            tag_h = bbox[3] - bbox[1]
            tag_y = current_bottom_y - tag_h - 10
            tag_data = (tesco_tag, tag_y, font_tag, tag_w, tag_h)
            current_bottom_y = tag_y - 15

        # C. Measure Clubcard Disclaimer
        disc_data = None
        if tile_type == "Clubcard Value Tile":
            c_date = spec.get("clubcard_date") or "ends date"
            disclaimer = f"Available in selected stores. Clubcard/app required. Ends {c_date}"
            disc_fs = max(MIN_FONT, int(H * 0.022))
            font_disc = load_font("Montserrat-Regular.ttf", disc_fs)
            font_sizes["clubcard_disclaimer"] = disc_fs
            bbox_d = draw.textbbox((0, 0), disclaimer, font=font_disc)
            disc_w = bbox_d[2] - bbox_d[0]
            disc_h = bbox_d[3] - bbox_d[1]
            disc_y = current_bottom_y - disc_h - 5
            disc_data = (disclaimer, disc_y, font_disc, disc_w, disc_h)
            current_bottom_y = disc_y - 15

        # D. Measure Subhead
        sub_text = spec.get("sub_message") or ""
        sub_data = None
        if sub_text:
            fs_sub = max(24, MIN_FONT, int(H * 0.042))
            font_sub = load_font("Montserrat-SemiBold.ttf", fs_sub)
            font_sizes["subhead"] = fs_sub
            sub_lines = wrap_text_width(sub_text, font_sub, W * 0.88, draw)
            line_h_sub = (
                draw.textbbox((0, 0), "Hg", font=font_sub)[3]
                - draw.textbbox((0, 0), "Hg", font=font_sub)[1]
                + 5
            )
            total_h_sub = line_h_sub * len(sub_lines)
            subhead_y = current_bottom_y - total_h_sub - 10
            sub_data = (sub_lines, subhead_y, line_h_sub, font_sub, total_h_sub)
            current_bottom_y = subhead_y - 10

        # E. Measure Headline
        headline_text = (spec.get("main_message") or "Headline").upper()
        fs_main = max(36, int(H * 0.07))
        font_main = load_font("Montserrat-Bold.ttf", fs_main)
        font_sizes["headline"] = fs_main
        headline_lines = wrap_text_width(headline_text, font_main, W * 0.88, draw)
        line_h_main = (
            draw.textbbox((0, 0), "Hg", font=font_main)[3]
            - draw.textbbox((0, 0), "Hg", font=font_main)[1]
            + 6
        )
        total_h_main = line_h_main * len(headline_lines)
        headline_y = current_bottom_y - total_h_main - 10

        # Draw dynamic backing strip under the full active text stack
        text_stack_top = int(headline_y)
        text_stack_box = (int(W * 0.04), text_stack_top, int(W * 0.96), int(text_stack_bottom))

        canvas, draw, local_text_color = draw_backing_if_needed(
            canvas, draw, text_stack_box, text_color, padding=14, opacity=170
        )

        # --- DRAW TEXT STACK ON TOP OF BACKING ---
        # Draw Headline
        max_head_w = 0
        for line in headline_lines:
            bbox_h = draw.textbbox((0, 0), line, font=font_main)
            max_head_w = max(max_head_w, bbox_h[2] - bbox_h[0])
        head_half_w = max_head_w // 2 + 4
        headline_box = (
            int(W // 2 - head_half_w),
            int(headline_y),
            int(W // 2 + head_half_w),
            int(headline_y + total_h_main),
        )
        for i, line in enumerate(headline_lines):
            draw.text(
                (W // 2, headline_y + i * line_h_main),
                line,
                anchor="mt",
                fill=local_text_color,
                font=font_main,
            )

        # Draw Subhead
        if sub_data:
            sub_lines, subhead_y, line_h_sub, font_sub, total_h_sub = sub_data
            max_sub_w = 0
            for line in sub_lines:
                bbox_s = draw.textbbox((0, 0), line, font=font_sub)
                max_sub_w = max(max_sub_w, bbox_s[2] - bbox_s[0])
            sub_half_w = max_sub_w // 2 + 4
            subhead_box = (
                int(W // 2 - sub_half_w),
                int(subhead_y),
                int(W // 2 + sub_half_w),
                int(subhead_y + total_h_sub),
            )
            for i, line in enumerate(sub_lines):
                draw.text(
                    (W // 2, subhead_y + i * line_h_sub),
                    line,
                    anchor="mt",
                    fill=local_text_color,
                    font=font_sub,
                )

        # Draw Clubcard Disclaimer
        if disc_data:
            disclaimer, disc_y, font_disc, disc_w, disc_h = disc_data
            disclaimer_box = (W // 2 - disc_w // 2, disc_y, W // 2 + disc_w // 2, disc_y + disc_h)
            draw.text(
                (W // 2, disc_y), disclaimer, anchor="mt", fill=local_text_color, font=font_disc
            )

        # Draw Tesco Tag
        if tag_data:
            tesco_tag, tag_y, font_tag, tag_w, tag_h = tag_data
            tag_box = (W // 2 - tag_w // 2, tag_y, W // 2 + tag_w // 2, tag_y + tag_h)
            draw.text((W // 2, tag_y), tesco_tag, anchor="mt", fill=local_text_color, font=font_tag)

        current_bottom_y = headline_y - 25

        # F. Visual band sizing
        vp_bottom = current_bottom_y
        vp_height = vp_bottom - current_top_y
        if vp_height < 50:
            vp_height = 50
        band_center = current_top_y + (vp_height // 2)

        target_h = int(vp_height * 0.88)
        calc_pw = int(target_h * p_ratio)

        # Left edge constraint checking (Value tile left of product)
        safe_margin_x = int(W * 0.05)
        current_left_edge = (W // 2) - (calc_pw // 2) - (gap + side_w if side_element else 0)

        if current_left_edge < safe_margin_x:
            available_left_width = (W // 2) - safe_margin_x
            required_left_width = (calc_pw // 2) + (gap + side_w if side_element else 0)
            scale_factor = available_left_width / required_left_width
            target_h = int(target_h * scale_factor)
            calc_pw = int(target_h * p_ratio)
            if side_element:
                side_w = int(side_w * scale_factor)
                side_h = int(side_h * scale_factor)
                gap = int(gap * scale_factor)

        px = (W - calc_pw) // 2
        py = band_center - (target_h // 2)

        product_resized = product.resize((calc_pw, target_h), Image.Resampling.LANCZOS)
        prod_shadow, shadow_offset = add_shadow(product_resized, blur_radius=25, offset=(0, 15))
        canvas.paste(prod_shadow, (px - shadow_offset, py - shadow_offset), prod_shadow)
        canvas.paste(product_resized, (px, py), product_resized)

        sx, sy = 0, 0
        if side_element:
            sx = px - gap - side_w
            sy = band_center - (side_h // 2)

    # --- 5. RENDER VALUE BADGE OR CTA (Left side / sx, sy) ---
    if side_element:
        if side_element == "CTA":
            cta_color = (0, 83, 159)  # Tesco Corporate Blue
            draw.rounded_rectangle(
                [sx, sy, sx + side_w, sy + side_h], radius=side_h // 2, fill=cta_color
            )
            cta_fs = max(MIN_FONT, int(side_h * 0.4))
            f_cta_render = load_font("Montserrat-Bold.ttf", cta_fs)
            font_sizes["cta"] = cta_fs
            draw.text(
                (sx + side_w // 2, sy + side_h // 2),
                cta_txt,
                anchor="mm",
                fill="white",
                font=f_cta_render,
            )

        elif side_element in ["Clubcard", "New", "WhiteTile"]:
            # Gold circular badge matching contextImg.png
            gold_bg = (230, 194, 128)  # #E6C280 light gold
            gold_border = (184, 144, 71)  # #B89047 dark gold
            text_color_badge = (0, 83, 159)  # deep blue

            # Keep it a perfect circle
            cc_w = min(side_w, side_h)
            cc_h = cc_w
            cc_x = sx + (side_w - cc_w) // 2
            cc_y = sy + (side_h - cc_h) // 2

            # Shadows only for New / White tiles. Clubcard Price MUST be flat (no shadow/gradient) to comply!
            if side_element != "Clubcard":
                shadow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
                ImageDraw.Draw(shadow_layer).ellipse(
                    [cc_x + 4, cc_y + 4, cc_x + cc_w + 4, cc_y + cc_h + 4], fill=(0, 0, 0, 40)
                )
                shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(3))
                canvas = Image.alpha_composite(canvas, shadow_layer)
                draw = ImageDraw.Draw(canvas)

            draw.ellipse(
                [cc_x, cc_y, cc_x + cc_w, cc_y + cc_h], fill=gold_bg, outline=gold_border, width=3
            )

            if side_element == "New":
                tile_fs = max(MIN_FONT, int(cc_h * 0.28))
                f_text = load_font("Montserrat-Bold.ttf", tile_fs)
                font_sizes["tile_label"] = tile_fs
                draw.text(
                    (cc_x + cc_w // 2, cc_y + cc_h // 2),
                    "NEW",
                    anchor="mm",
                    fill=text_color_badge,
                    font=f_text,
                )
            elif side_element == "Clubcard":
                tile_top_fs = max(MIN_FONT, int(cc_h * 0.15))
                f_top = load_font("Montserrat-Bold.ttf", tile_top_fs)
                font_sizes["tile_label"] = tile_top_fs
                draw.text(
                    (cc_x + cc_w // 2, cc_y + cc_h * 0.3),
                    "CLUBCARD",
                    anchor="mm",
                    fill=text_color_badge,
                    font=f_top,
                )
                price = spec.get("clubcard_price") or "£0.00"
                tile_price_fs = max(MIN_FONT, int(cc_h * 0.35))
                f_price = load_font("Montserrat-Bold.ttf", tile_price_fs)
                font_sizes["tile_price"] = tile_price_fs
                draw.text(
                    (cc_x + cc_w // 2, cc_y + cc_h * 0.55),
                    price,
                    anchor="mm",
                    fill=text_color_badge,
                    font=f_price,
                )
                tile_bot_fs = max(MIN_FONT, int(cc_h * 0.13))
                f_bot = load_font("Montserrat-Bold.ttf", tile_bot_fs)
                font_sizes["tile_footer"] = tile_bot_fs
                draw.text(
                    (cc_x + cc_w // 2, cc_y + cc_h * 0.78),
                    "PRICE",
                    anchor="mm",
                    fill=text_color_badge,
                    font=f_bot,
                )
            elif side_element == "WhiteTile":
                price_text = spec.get("value_tile_text") or "£0.00"
                tile_price_fs = max(MIN_FONT, int(cc_h * 0.32))
                f_price = load_font("Montserrat-Bold.ttf", tile_price_fs)
                font_sizes["tile_price"] = tile_price_fs
                draw.text(
                    (cc_x + cc_w // 2, cc_y + cc_h // 2),
                    price_text,
                    anchor="mm",
                    fill=text_color_badge,
                    font=f_price,
                )

    # --- 6. METADATA RETURN FOR AUTO-VALIDATION ---
    tile_template = None
    if side_element and side_element in ["Clubcard", "New", "WhiteTile"]:
        tile_template = canvas.crop((sx, sy, sx + side_w, sy + side_h))

    layout_meta = {
        "tile_box": (sx, sy, sx + side_w, sy + side_h)
        if (side_element and side_element in ["Clubcard", "New", "WhiteTile"])
        else None,
        "product_box": (px, py, px + calc_pw, py + target_h),
        "logo_box": (logo_x, logo_y, logo_x + logo_target_w, logo_y + logo_h),
        "tile_template": tile_template,
        "text_boxes": {
            "headline": headline_box,
            "subhead": subhead_box,
            "tesco_tag": tag_box,
            "clubcard_disclaimer": disclaimer_box,
        },
        "lockup_box": lockup_box,
        "is_alcohol": is_alcohol,
        "font_sizes": font_sizes,
    }

    return canvas, layout_meta
