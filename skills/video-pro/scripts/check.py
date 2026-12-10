"""Contact sheet and machine pass/fail checks for a video page. Imported by render.py (keep this file next to it).

Add data-check-ignore to an element that breaks a rule on purpose (a watermark, a ticker); it and its children are skipped.

A page exposes a deterministic window.render(t). `sheet` tiles sampled frames into one image to look at.
`check` renders the same frames and reports, per frame: text overflowing its box, content outside the
canvas, overlapping cards, text contrast below WCAG AA, and non-determinism (the same t rendered twice must
hash the same). On the vertical 1080x1920 stage it also flags text in the Shorts/Reels/TikTok UI zones
(safe-zone): the top 220px, the bottom 420px, and the right-hand button rail (x > 940, y 880-1500). Position rules
(outside-canvas, safe-zone) count only when the element is still out of place half a second later, so a label sliding
in at a beat start is not flagged; contrast counts only when it also fails half a second before or after, so a fade is
not flagged. The report is JSON on stdout; the exit status is non-zero when anything failed.

The two copies (video-basic and video-pro) must stay byte-identical; CI compares them.
"""
import base64, hashlib, html, json, sys
from pathlib import Path

VISIBLE = 0.9  # frames mid-fade are skipped for an element: its effective opacity must reach this

HIDE_TEXT = "*{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;caret-color:transparent!important}"

PROBE = r"""
async ([W, H, VISIBLE, bgUrl]) => {
  const img = new Image();
  img.src = bgUrl;
  await img.decode();
  const cv = document.createElement('canvas');
  cv.width = W; cv.height = H;
  const ctx = cv.getContext('2d');
  ctx.drawImage(img, 0, 0, W, H);  // the screenshot may be larger than the stage (--size)
  const parse = (s) => {
    const m = s && s.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  };
  const lin = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
  const lum = (c) => 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b);
  const over = (f, b) => ({ r: f.r * f.a + b.r * (1 - f.a), g: f.g * f.a + b.g * (1 - f.a), b: f.b * f.a + b.b * (1 - f.a), a: 1 });
  const sel = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) return s + '#' + el.id;
    const c = [...el.classList].slice(0, 2).join('.');
    return c ? s + '.' + c : s;
  };
  const shown = (el) => {
    let op = 1;
    for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden') return 0;
      op *= parseFloat(cs.opacity);
    }
    return op;
  };
  const issues = [];
  const add = (check, el, detail) => issues.push({ check, element: sel(el), text: (el.textContent || '').trim().slice(0, 40), detail });
  const cards = [];
  for (const el of document.body.querySelectorAll('*')) {
    if (['SCRIPT', 'STYLE', 'BR'].includes(el.tagName) || el.closest('[data-check-ignore]')) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const op = shown(el);
    if (op < VISIBLE) continue;
    const cs = getComputedStyle(el);
    const hasText = [...el.childNodes].some((n) => n.nodeType === 3 && /[\p{L}\p{N}]/u.test(n.textContent));  // punctuation-only (separators, commas) is decoration
    const bg = parse(cs.backgroundColor);
    const bw = parseFloat(cs.borderTopWidth) + parseFloat(cs.borderLeftWidth);
    const isCard = r.width >= 60 && r.height >= 30 && r.width * r.height < W * H * 0.6 &&
      ((bg && bg.a > 0.3) || (bw > 0 && cs.borderTopStyle !== 'none')) &&
      (parseFloat(cs.borderTopLeftRadius) > 0 || bw > 0);
    if (isCard && /[\p{L}\p{N}]/u.test(el.textContent)) cards.push({ el, r });  // empty rings and highlights are overlays, not cards
    if (hasText) {
      if (r.left < -2 || r.top < -2 || r.right > W + 2 || r.bottom > H + 2)
        add('outside-canvas', el, `box ${Math.round(r.left)},${Math.round(r.top)} to ${Math.round(r.right)},${Math.round(r.bottom)} on a ${W}x${H} canvas`);
      else if (W === 1080 && H === 1920 && (r.top < 218 || r.bottom > 1502 || (r.right > 942 && r.bottom > 882 && r.top < 1500)))
        add('safe-zone', el, `box ${Math.round(r.left)},${Math.round(r.top)} to ${Math.round(r.right)},${Math.round(r.bottom)} reaches the platform UI (top 220, bottom 420, right rail x>940 from y 880)`);
    }
    if (hasText && cs.display !== 'inline') {
      const dw = el.scrollWidth - el.clientWidth, dh = el.scrollHeight - el.clientHeight;
      const slack = 0.5 * parseFloat(cs.fontSize);  // glyphs may poke past a tight line-height
      if (el.clientWidth > 0 && (dw > 1 || dh > slack)) add('text-overflow', el, `content is ${el.scrollWidth}x${el.scrollHeight} in a ${el.clientWidth}x${el.clientHeight} box`);
    }
    // text with its own shadow carries a halo this measure cannot see; gradient-clipped text has no flat colour
    if (hasText && cs.textShadow === 'none' && !(cs.backgroundClip === 'text' || cs.webkitBackgroundClip === 'text')) {
      const fg = parse(cs.color);
      const x0 = Math.max(0, Math.floor(r.left)), y0 = Math.max(0, Math.floor(r.top));
      const w = Math.min(W, Math.ceil(r.right)) - x0, h = Math.min(H, Math.ceil(r.bottom)) - y0;
      if (fg && w > 0 && h > 0) {
        // the frame with all text made transparent: what the text sits on
        const d = ctx.getImageData(x0, y0, w, h).data;
        let R = 0, G = 0, B = 0, n = d.length / 4;
        for (let k = 0; k < d.length; k += 4) { R += d[k]; G += d[k + 1]; B += d[k + 2]; }
        const back = { r: R / n, g: G / n, b: B / n, a: 1 };
        const f = over({ ...fg, a: fg.a * op }, back);
        const L1 = lum(f), L2 = lum(back);
        const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
        const px = parseFloat(cs.fontSize), bold = parseInt(cs.fontWeight) >= 700;
        const need = px >= 24 || (px >= 18.66 && bold) ? 3 : 4.5;
        if (ratio < need) add('contrast', el, `${ratio.toFixed(2)}:1, needs ${need}:1 (${px}px)`);
      }
    }
  }
  for (let i = 0; i < cards.length && i < 400; i++)
    for (let j = i + 1; j < cards.length && j < 400; j++) {
      const a = cards[i], b = cards[j];
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const w = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
      const h = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
      if (w <= 0 || h <= 0) continue;
      const small = Math.min(a.r.width * a.r.height, b.r.width * b.r.height);
      if (w * h > small * 0.1) add('card-overlap', a.el, `overlaps ${sel(b.el)} by ${Math.round(w)}x${Math.round(h)}px`);
    }
  return issues;
}
"""


def sample_times(pg, times, n=8):
    """Explicit times if given, else n evenly spaced through window.DURATION."""
    if times:
        return [float(t) for t in times]
    dur = pg.evaluate("window.DURATION")
    if not dur:
        raise SystemExit("Give times in seconds, or set window.DURATION in the page.")
    return [round((i + 0.5) * dur / n, 2) for i in range(n)]


def _shot(pg, t, **kw):
    pg.evaluate(f"render({t})")
    return pg.screenshot(**kw)


def sheet(pg, times, out, browser, cols=3, tile=640):
    """Tile the frames at `times` into one JPEG at `out`, each labelled with its time."""
    cells = []
    for t in times:
        b64 = base64.b64encode(_shot(pg, t, type="jpeg", quality=85)).decode()
        cells.append(f'<figure><img src="data:image/jpeg;base64,{b64}"><figcaption>{html.escape(str(t))}s</figcaption></figure>')
    page = browser.new_page(viewport={"width": cols * (tile + 12) + 12, "height": 400})
    page.set_content(
        f"<style>body{{margin:0;background:#111;display:grid;grid-template-columns:repeat({cols},{tile}px);gap:12px;padding:12px}}"
        "figure{margin:0}img{width:100%;display:block}figcaption{font:600 18px sans-serif;color:#eee;padding:4px 0}</style>" + "".join(cells))
    page.wait_for_timeout(200)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(out), type="jpeg", quality=90, full_page=True)
    page.close()
    print("sheet", out, file=sys.stderr)


DIFF = r"""
async ([a, b]) => {
  const load = async (u) => { const i = new Image(); i.src = u; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const x = c.getContext('2d'); x.drawImage(i, 0, 0); return x.getImageData(0, 0, i.width, i.height).data; };
  const A = await load(a), B = await load(b);
  let n = 0;
  for (let k = 0; k < A.length; k += 4)
    if (Math.abs(A[k] - B[k]) > 8 || Math.abs(A[k + 1] - B[k + 1]) > 8 || Math.abs(A[k + 2] - B[k + 2]) > 8) n++;
  return n / (A.length / 4);
}
"""

DIFF_LIMIT = 0.0005  # a render whose pixels differ by more than this fraction is not deterministic (anti-aliasing noise is below it)


def _png_url(png):
    return "data:image/png;base64," + base64.b64encode(png).decode()


def _probe(pg, t):
    """Render t and return the static-rule issues for that frame."""
    size = pg.viewport_size
    pg.evaluate(f"render({t})")
    hide = pg.add_style_tag(content=HIDE_TEXT)  # a text-free copy of the frame, to measure contrast against
    notext = pg.screenshot(type="png")
    hide.evaluate("e => e.remove()")
    return pg.evaluate(PROBE, [size["width"], size["height"], VISIBLE, _png_url(notext)])


SETTLE = 0.5  # seconds: a transition (fade, pop-in, slide) is over by then
POSITION = {"outside-canvas", "safe-zone"}


def _settled(pg, t, issues):
    """Drop failures that only exist mid-transition.

    Contrast: a fade or pop-in passes through low contrast on its way, so the same element must also fail
    SETTLE seconds before or after. Position (outside-canvas, safe-zone): a label sliding in at a beat start
    sits off the canvas for its first frames, so the same element must still be out of place SETTLE seconds
    later. Probes only the neighbours a failing rule needs.
    """
    key = lambda i: (i["check"], i["element"], i["text"])
    probes = {}
    def at(n):
        if n not in probes:
            probes[n] = {key(i) for i in _probe(pg, n)}
        return probes[n]
    kept = []
    for i in issues:
        if i["check"] == "contrast":
            near = [n for n in (t - SETTLE, t + SETTLE) if n >= 0]
            if not any(key(i) in at(n) for n in near):
                continue
        elif i["check"] in POSITION and key(i) not in at(t + SETTLE):
            continue
        kept.append(i)
    return kept


def check(pg, times, page_label):
    """Run every check at each time. Prints the JSON report; exits 1 if anything failed."""
    frames = []
    _shot(pg, times[0], type="png")  # warm-up: the first paint after load can differ from later ones
    for t in times:
        first = _shot(pg, t, type="png")
        issues = _probe(pg, t)
        issues = _settled(pg, t, issues)
        again = _shot(pg, t, type="png")  # render(t) a second time
        if hashlib.sha256(first).digest() != hashlib.sha256(again).digest():
            frac = pg.evaluate(DIFF, [_png_url(first), _png_url(again)])
            if frac > DIFF_LIMIT:
                issues.append({"check": "determinism", "element": "page", "text": "", "detail": f"rendering the same t twice differs in {frac:.2%} of pixels"})
        frames.append({"t": t, "ok": not issues, "issues": issues})
    ok = all(f["ok"] for f in frames)
    import os
    os.set_blocking(1, True)  # Playwright leaves the shared pipe non-blocking; a long report would raise BlockingIOError
    print(json.dumps({"page": page_label, "ok": ok, "frames": frames}, indent=2))
    for f in frames:
        for i in f["issues"]:
            print(f'FAIL t={f["t"]} {i["check"]} {i["element"]} {i["text"]!r}: {i["detail"]}', file=sys.stderr)
    if not ok:
        raise SystemExit(1)
