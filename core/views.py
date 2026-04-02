import json
import random
import io
import os
from django.shortcuts import render
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from django.conf import settings

# ─────────────────────────────────────────────
#  Page views
# ─────────────────────────────────────────────
def home(request):        return render(request, 'home.html')
def camera(request):      return render(request, 'camera.html')
def editor(request):      return render(request, 'editor.html')
def ar_preview(request):  return render(request, 'ar_preview.html')
def category(request):    return render(request, 'category.html')


def _load_detection_dependencies():
    try:
        import numpy as np
        from PIL import Image
    except Exception as exc:
        raise RuntimeError(
            "Flower detection dependencies are unavailable. "
            "Install Pillow and numpy in the deployment environment."
        ) from exc
    return np, Image


# ─────────────────────────────────────────────
#  PWA — Service Worker (must be served from root /)
# ─────────────────────────────────────────────
@never_cache
def service_worker(request):
    sw_path = os.path.join(settings.BASE_DIR, 'static', 'js', 'service-worker.js')
    try:
        with open(sw_path, 'r') as f:
            content = f.read()
    except FileNotFoundError:
        content = "// service-worker.js not found — check static/js/ folder"
    return HttpResponse(
        content,
        content_type='application/javascript',
        headers={
            'Service-Worker-Allowed': '/',
            'Cache-Control': 'no-cache, no-store, must-revalidate',
        }
    )


# ─────────────────────────────────────────────
#  Flower definitions — (name, hue_ranges, sat_min, val_min, val_max, priority)
#  FIX: Rose priority raised to 10, Sunflower lowered to 8
# ─────────────────────────────────────────────
FLOWER_COLORS = [
    ("Rose",      [(0, 12), (348, 360)],   110,  50, 255, 11),
    ("Sunflower", [(22, 68)],               90, 110, 255, 10),
    ("Tulip",     [(320, 347)],             70,  85, 255,  9),
    ("Hibiscus",  [(12, 24)],              110,  60, 230,  6),
    ("Lily",      [(24, 42)],               60, 120, 255,  5),
    ("Cosmos",    [(285, 319)],             70,  70, 255,  7),
    ("Orchid",    [(250, 284)],             60,  60, 255,  6),
]

FLOWER_MAP = {
    "Rose":       {"svg_file": "rose.svg",       "matched_color": "#FF5C8A", "dominant_color": "#E8507A"},
    "Hibiscus":   {"svg_file": "hibiscus.svg",   "matched_color": "#E53935", "dominant_color": "#C62828"},
    "Cosmos":     {"svg_file": "cosmos.svg",     "matched_color": "#AB47BC", "dominant_color": "#8E24AA"},
    "Tulip":      {"svg_file": "tulip.svg",      "matched_color": "#EF476F", "dominant_color": "#D63A5F"},
    "Sunflower":  {"svg_file": "sunflower.svg",  "matched_color": "#FFD166", "dominant_color": "#F0C050"},
    "Daisy":      {"svg_file": "daisy.svg",      "matched_color": "#FFFDE7", "dominant_color": "#F5F5DC"},
    "Orchid":     {"svg_file": "orchid.svg",     "matched_color": "#CE93D8", "dominant_color": "#BA68C8"},
    "Lily":       {"svg_file": "lily.svg",       "matched_color": "#FF8A65", "dominant_color": "#FF7043"},
    "Wildflower": {"svg_file": "wildflower.svg", "matched_color": "#8338EC", "dominant_color": "#7020D0"},
}

FALLBACK_RESULT = {
    "flower_type":    "Wildflower",
    "matched_color":  "#8338EC",
    "dominant_color": "#7020D0",
    "confidence":     0.35,
    "svg_file":       "wildflower.svg",
    "detected":       True,
    "notes":          "Hindi ma-identify. I-focus ang bulaklak sa gitna ng frame.",
}


# ─────────────────────────────────────────────
#  RGB → HSV (numpy only, no cv2)
# ─────────────────────────────────────────────
def rgb_to_hsv(p):
    """p: (H,W,3) float32 0-1. Returns hue 0-360, sat 0-255, val 0-255."""
    np, _ = _load_detection_dependencies()
    r, g, b   = p[:,:,0], p[:,:,1], p[:,:,2]
    maxc      = np.maximum(np.maximum(r, g), b)
    delta     = maxc - np.minimum(np.minimum(r, g), b)
    hue       = np.zeros_like(maxc)
    mr = (maxc == r) & (delta > 0)
    mg = (maxc == g) & (delta > 0)
    mb = (maxc == b) & (delta > 0)
    hue[mr]   = (60 * ((g[mr] - b[mr]) / delta[mr])) % 360
    hue[mg]   = (60 * ((b[mg] - r[mg]) / delta[mg]) + 120) % 360
    hue[mb]   = (60 * ((r[mb] - g[mb]) / delta[mb]) + 240) % 360
    sat       = np.where(maxc > 0, (delta / maxc) * 255, 0)
    val       = maxc * 255
    return hue, sat, val


# ─────────────────────────────────────────────
#  Main detection function
# ─────────────────────────────────────────────
def detect_flower_by_color(image_bytes: bytes):
    np, Image = _load_detection_dependencies()
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")

    # ── Crop center 55% — ignore edges (background, hands, clothing) ──────
    w, h   = img.size
    cx, cy = w // 2, h // 2
    cw, ch = int(w * 0.40), int(h * 0.40)
    img    = img.crop((cx - cw//2, cy - ch//2, cx + cw//2, cy + ch//2))
    img    = img.resize((160, 160), Image.LANCZOS)

    pixels = np.array(img, dtype=np.float32) / 255.0
    hue, sat, val = rgb_to_hsv(pixels)

    # ── Background / noise masks ──────────────────────────────────────────
    is_white = (sat < 45)  & (val > 185)
    is_dark  =               (val < 25)
    is_green = (hue >= 65)  & (hue <= 165) & (sat > 35)

    # FIX: Old range (5-25) overlapped with red flowers (hue ~0-15).
    # Tightened to (8-22) with stricter sat/val so red petals are NOT filtered.
    is_skin  = (hue >= 8)   & (hue <= 22)  & (sat > 20) & (sat < 90)  & (val > 170)

    is_blue  = (hue >= 185) & (hue <= 260) & (sat > 40)

    valid       = ~is_white & ~is_dark & ~is_green & ~is_skin & ~is_blue
    valid_count = int(np.sum(valid))

    print(f"[detect] valid px={valid_count} | white={int(np.sum(is_white))} "
          f"green={int(np.sum(is_green))} skin={int(np.sum(is_skin))} blue={int(np.sum(is_blue))}")

    if valid_count < 24:
        return None

    vh = hue[valid]
    vs = sat[valid]
    vv = val[valid]

    # Dominant hue snapshot for color-family routing
    hue_bins = (vh // 6).astype(np.int16)
    hue_unique, hue_counts = np.unique(hue_bins, return_counts=True)
    dom_hue = float(hue_unique[np.argmax(hue_counts)] * 6) if len(hue_unique) else 0.0
    dom_sat = float(np.median(vs)) if len(vs) else 0.0
    dom_val = float(np.median(vv)) if len(vv) else 0.0

    scores = {}
    for name, hue_ranges, sat_min, val_min, val_max, priority in FLOWER_COLORS:
        in_hue = np.zeros(valid_count, dtype=bool)
        for hmin, hmax in hue_ranges:
            in_hue |= (vh >= hmin) & (vh <= hmax)
        matched      = int(np.sum(in_hue & (vs >= sat_min) & (vv >= val_min) & (vv <= val_max)))
        ratio        = matched / valid_count
        scores[name] = (ratio * (1 + priority * 0.08), ratio, matched)

    top = sorted(scores.items(), key=lambda x: -x[1][0])[:4]
    print("[detect] scores:", {k: f"{v[0]:.3f}(r={v[1]:.3f},px={v[2]})" for k,v in top})

    best        = max(scores, key=lambda k: scores[k][0])
    if (dom_hue <= 12 or dom_hue >= 348) and dom_sat >= 100:
        best = "Rose"
    elif 22 <= dom_hue <= 68 and dom_sat >= 80 and dom_val >= 110:
        best = "Sunflower"
    elif 320 <= dom_hue <= 347 and dom_sat >= 65:
        best = "Tulip"
    elif 285 <= dom_hue < 320 and dom_sat >= 65:
        best = "Cosmos"
    elif 250 <= dom_hue < 285 and dom_sat >= 55:
        best = "Orchid"
    elif 12 < dom_hue < 24 and dom_sat >= 100:
        best = "Hibiscus"
    elif 24 <= dom_hue < 42 and dom_sat >= 55:
        best = "Lily"

    best_score, best_ratio, best_px = scores[best]

    if best_ratio < 0.02 and best_px < 3:
        print(f"[detect] Score too low ({best_score:.3f}), fallback.")
        return None

    # ── FIX: Dominant color via bucketing (mode) instead of mean ──────────
    # Mean gives grayish/washed-out color. Mode gives the actual dominant hue.
    raw    = (pixels * 255).astype(np.uint8)
    flat_r = raw[:,:,0][valid]
    flat_g = raw[:,:,1][valid]
    flat_b = raw[:,:,2][valid]

    buckets_r = (flat_r // 32) * 32
    buckets_g = (flat_g // 32) * 32
    buckets_b = (flat_b // 32) * 32
    combined  = buckets_r.astype(np.int64) * 65536 + buckets_g.astype(np.int64) * 256 + buckets_b.astype(np.int64)
    unique, counts = np.unique(combined, return_counts=True)
    most_common    = unique[np.argmax(counts)]
    mr  = int((most_common >> 16) & 0xFF)
    mg  = int((most_common >> 8)  & 0xFF)
    mb  = int(most_common         & 0xFF)
    dom = f"#{mr:02X}{mg:02X}{mb:02X}"

    conf = min(0.95, max(0.38, best_score * 3.2))
    print(f"[detect] ✅ {best} | conf={conf:.2f} | color={dom}")

    return {
        "flower_type":    best,
        "confidence":     round(conf, 2),
        "dominant_color": dom,
        "notes":          f"{best} detected based on petal color analysis.",
    }


# ─────────────────────────────────────────────
#  API: POST /api/detect/
# ─────────────────────────────────────────────
@csrf_exempt
@require_POST
def detect_flower(request):
    image_file = request.FILES.get("file")
    if not image_file:
        return JsonResponse({"error": "No image provided."}, status=400)

    image_bytes = image_file.read()

    try:
        result = detect_flower_by_color(image_bytes)

        if result is None:
            return JsonResponse(FALLBACK_RESULT)

        ftype = result["flower_type"]
        info  = FLOWER_MAP.get(ftype, FLOWER_MAP["Wildflower"])

        return JsonResponse({
            "detected":       True,
            "flower_type":    ftype,
            "confidence":     result["confidence"],
            "matched_color":  info["matched_color"],
            "dominant_color": result["dominant_color"],
            "svg_file":       info["svg_file"],
            "notes":          result["notes"],
        })

    except RuntimeError as exc:
        return JsonResponse({
            "detected": False,
            "error": str(exc),
        }, status=503)
    except Exception as exc:
        import traceback; traceback.print_exc()
        print(f"[detect_flower] ❌ {exc}")
        return JsonResponse(FALLBACK_RESULT)


# ─────────────────────────────────────────────
#  Save bouquet
# ─────────────────────────────────────────────
@csrf_exempt
@require_POST
def save_bouquet(request):
    try:
        data = json.loads(request.body)
        return JsonResponse({"status": "saved", "id": f"bouquet-{random.randint(1000,9999)}"})
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=400)
