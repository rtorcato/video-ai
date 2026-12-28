# Motion and kinetic type

Recipes for a punchier, type-led video: a serif italic key word inside a tight sans headline, flat backgrounds that change between scenes, and graphics that move because something happens. They add to a page; they are not a template or a style. Start from `templates/index.html` (or a style template you are already using), keep [the `render(t)` rules](style.md#rules-for-rendert), and take only the recipes the script needs.

Use them when the user asks for kinetic type, motion graphics, a social-style edit or "more movement", or when a beat is one sentence that would otherwise sit still. Leave them out of calm tutorials and terminal walkthroughs. Everything here is flat: no 3D.

## Demos

Four short videos made with these recipes; the [recipe table](#recipes) says which shows what. The `type` one is also a page you can copy: [`examples/kinetic-type`](../../../examples/kinetic-type/index.html).

[type](https://media.torcato.dev/video-ai/motion/type.mp4) · [paper](https://media.torcato.dev/video-ai/motion/paper.mp4) · [route](https://media.torcato.dev/video-ai/motion/route.mp4) · [rail](https://media.torcato.dev/video-ai/motion/rail.mp4)

## Type

- **Two voices in one headline.** A tight sans (Inter Tight 600 to 800, letter-spacing −0.045em) for the sentence, and Playfair Display Italic for the one word that carries it. One serif word or phrase per headline. More than that and nothing stands out.
- **Big and small.** Set the key word on its own line at 1.5 to 2.5 times the size of the lead-in, rather than bolding it.
- **Entrances.** Rise word by word with a slight blur for headlines. Type on, letter by letter, for short asides and labels.

Both fonts are vendored (SIL OFL), so renders need no network. Link the stylesheet and `render.py` copies `fonts/` next to the page. The colours below are placeholders: choose the palette for each video, from the project's `brand.json` first, and let `render.py check` confirm the contrast.

```html
<link href="fonts/fonts.css" rel="stylesheet">
```

```css
:root { --bg: #f5f7fb; --ink: #101426; --accent: #3b5bdb; --pill: #d3f9d8; }
.pf { font-family: 'Playfair Display', Georgia, serif; font-style: italic; font-weight: 500; letter-spacing: -.025em; }
.kt { position: absolute; font-family: 'Inter Tight', sans-serif; font-weight: 600; letter-spacing: -.045em; line-height: 1.05; white-space: pre; color: var(--ink); }
.pill { position: absolute; height: 132px; border-radius: 66px; overflow: hidden; background: var(--pill); white-space: nowrap; }
.pill b { position: absolute; left: 18px; top: 18px; width: 96px; height: 96px; border-radius: 50%; display: grid; place-items: center; background: var(--accent); color: #fff; font-size: 50px; }
.pill span { position: absolute; left: 150px; top: 34px; font-size: 54px; }
```

## Graphics

- **Grid slide:** a faint square grid over a flat colour, with tiny labels in the corners (`02 / RECIPE` top left, the video's name top right) and, if you like, corner brackets. Let the grid drift a few pixels over the beat.

  ```css
  .grid { position: absolute; inset: -80px; background-image: linear-gradient(rgba(16,20,38,.08) 2px, transparent 2px), linear-gradient(90deg, rgba(16,20,38,.08) 2px, transparent 2px); background-size: 320px 280px; }
  ```

- **Numbered pills** joined by dotted lines, for a recipe or a flow ([below](#numbered-pills-and-dotted-lines)).
- **White cards** for one chart or one counter each. Label sample data as sample data.
- **Small stickers** on headline corners: flowers, sparks, asterisks that you draw yourself. Never lift sticker art from someone else's video.
- **Flat backgrounds** that change colour from scene to scene. Cut hard, or wipe the new scene in as a growing circle: ``scene.style.clipPath = k >= 1 ? 'none' : `circle(${k * 1500}px at 960px 820px)` ``.

## Recipes

Paste the helpers once. Each recipe then builds its elements once and defines `draw(t)`, with `t` in seconds from the start of the beat. Give each one its own scope and container, and call it from the page's `render(t)`:

```text
const headline = (() => { /* recipe */ return draw })();
// in render(t): headline(t - beat.start)
```

They are written for a 1920x1080 stage. Text goes in with `textContent`, so a line from `beats.json` can't inject markup.

```js
const $ = id => document.getElementById(id);
const stage = $('stage') || document.body;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const P = (t, s, d) => clamp((t - s) / d);            // progress of a window starting at s, lasting d
const eo = x => 1 - Math.pow(1 - x, 3);
const eio = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
const back = x => x <= 0 ? 0 : 1 + 2.9 * Math.pow(x - 1, 3) + 1.9 * Math.pow(x - 1, 2); // overshoot, then settle
const lerp = (a, b, k) => a + (b - a) * k;
const hash = (a, b = 0) => { const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return s - Math.floor(s); }; // seeded, never Math.random()
const add = (parent, html) => { parent.insertAdjacentHTML('beforeend', html); return parent.lastElementChild; };
const word = (parent, text, cls = '') => { const n = add(parent, `<span class="${cls}" style="display:inline-block"></span>`); n.textContent = text; return n; };
// Directional motion blur from real speed in px per second, like a camera shutter at 30 fps.
let blurs = 0;
function blurrer(node) {
  const id = `mb${blurs++}`;
  const g = add(document.body, `<svg width="0" height="0" style="position:absolute"><filter id="${id}" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="0"/></filter></svg>`).querySelector('feGaussianBlur');
  return (vx, vy = 0) => {
    const x = Math.min(70, Math.abs(vx) * .009), y = Math.min(70, Math.abs(vy) * .009);
    g.setAttribute('stdDeviation', `${x.toFixed(1)} ${y.toFixed(1)}`);
    node.style.filter = x + y < 1.2 ? 'none' : `url(#${id})`;
  };
}
```

| Recipe | Use it for | Demo |
|---|---|---|
| [Words rise](#words-rise) | any headline | all |
| [Type-on with a sticker](#type-on-with-a-sticker) | a short aside said to camera | type |
| [Numbered pills and dotted lines](#numbered-pills-and-dotted-lines) | two inputs make one output | type |
| [Pixel-block dissolve](#pixel-block-dissolve) | a chart or card arriving | type |
| [Stop motion and torn paper](#stop-motion-and-torn-paper) | a handmade, cut-and-paste section | paper |
| [Page rip](#page-rip) | leaving one idea for a very different one | paper |
| [Camera travels a route](#camera-travels-a-route) | steps that are places; a journey | route |
| [Pin drop](#pin-drop) | marking a step or place as it is named | route |
| [Balance scale](#balance-scale) | trade-offs, two sides adding up | route |
| [Ring counter](#ring-counter) | one percentage or score | route |
| [Whip-pan card rail](#whip-pan-card-rail) | three to five features in a row | rail |
| [Poster slices](#poster-slices) | before and after, or old and new | rail |
| [Windows into a folder](#windows-into-a-folder) | too many things becoming one | desk |
| [Jump-cut captions](#jump-cut-captions) | words that must be read with the sound off | edit |
| [Ripple cut](#ripple-cut) | removing waste from a timeline or list | edit |
| [Letters fly in and wave](#letters-fly-in-and-wave) | a two or three word punchline | letters |
| [Zoom through a letter](#zoom-through-a-letter) | a transition out of a single big word | letters |
| [Falling discs](#falling-discs) | a playful beat before the close | letters |
| [Brush-stroke wipe](#brush-stroke-wipe) | the end card | letters |

### Words rise

`*stars*` mark the serif word, as in `beats.json`.

```js
const line = add(stage, '<div class="kt" style="left:150px;top:420px;font-size:130px"></div>');
const words = 'Ship it *today*'.split(' ').map((w, i) => {
  if (i) line.append(' ');
  return word(line, w.replaceAll('*', ''), w.startsWith('*') ? 'pf' : '');
});
function draw(t) {
  words.forEach((n, i) => {
    const k = eo(P(t, .2 + i * .11, .5));
    n.style.opacity = clamp(k * 1.3);
    n.style.transform = `translateY(${(1 - k) * .55}em)`;
    n.style.filter = k < .97 ? `blur(${(1 - k) * 7}px)` : 'none';
  });
}
```

### Type-on with a sticker

The sticker lands first and pulls the eye to where the text will start.

```js
const petals = (n, r, d) => Array.from({ length: 181 }, (_, i) => { const a = i / 90 * Math.PI, q = r + d * Math.cos(n * a); return `${i ? 'L' : 'M'}${(q * Math.sin(a)).toFixed(1)} ${(-q * Math.cos(a)).toFixed(1)}`; }).join('') + 'Z';
const sticker = add(stage, `<svg style="position:absolute;left:96px;top:380px" width="96" height="96" viewBox="-50 -50 100 100"><path d="${petals(5, 36, 13)}" fill="var(--accent)"/><circle r="11" fill="var(--bg)"/></svg>`);
const line = add(stage, '<div class="kt" style="left:180px;top:440px;font-size:80px"></div>');
const chars = [...'no timeline needed'].map(c => word(line, c));
function draw(t) {
  const k = P(t, .1, .45);
  sticker.style.transform = `scale(${back(k)}) rotate(${lerp(-120, 0, eo(k)) + 9 * Math.sin(t * 1.5)}deg)`;
  chars.forEach((n, i) => { n.style.opacity = P(t, .35 + i / 20, .13); });
}
```

### Numbered pills and dotted lines

Each pill opens from its number. The dots run to the result, which appears last.

```js
const pill = (x, y, w, n, label, at) => {
  const p = add(stage, `<div class="pill kt" style="left:${x}px;top:${y}px"><b></b><span></span></div>`);
  p.querySelector('b').textContent = n;
  p.querySelector('span').textContent = label;
  return { p, w, at };
};
const pills = [pill(220, 300, 560, '1', 'Your footage', .2), pill(1140, 300, 560, '2', 'A web page', .6), pill(640, 700, 640, '+', 'Finished video', 1.7)];
const svg = add(stage, '<svg style="position:absolute;left:0;top:0" width="1920" height="1080"></svg>');
const dots = [[500, 1], [1420, -1]].map(([x, side]) => Array.from({ length: 40 }, (_, i) => {
  const u = i / 39;
  return add(svg, `<circle cx="${x + side * 440 * clamp(u * 2 - 1)}" cy="${450 + 250 * clamp(u * 1.5)}" r="4" fill="var(--accent)"/>`);
}));
function draw(t) {
  for (const { p, w, at } of pills) {
    const a = eo(P(t, at, .3)), b = eo(P(t, at + .12, .6));
    p.style.width = `${lerp(132, w, b)}px`;
    p.style.opacity = a;
    p.style.transform = `scale(${lerp(.6, 1, a)})`;
  }
  dots.forEach((line, j) => line.forEach((c, i) => { c.style.opacity = clamp(eio(P(t, 1 + j * .15, .75)) * 40 - i); }));
}
```

### Pixel-block dissolve

Blocks arrive from the right in a seeded order. Run it backwards to break a slide apart.

```js
const card = add(stage, '<div style="position:absolute;left:180px;top:240px;width:1560px;height:600px;background:var(--pill);border-radius:34px"></div>');
function pixels(n, k, w, h, cell = 24) {
  let d = '';
  for (let j = 0; j < Math.ceil(h / cell); j++) for (let i = 0; i < Math.ceil(w / cell); i++) {
    if (k > (1 - (i + .5) * cell / w) * .6 + hash(i, j) * .35) d += `M${i * cell} ${j * cell}h${cell + .5}v${cell + .5}h${-cell - .5}Z`;
  }
  n.style.clipPath = k >= 1 ? 'none' : d ? `path('${d}')` : 'inset(100%)';
}
function draw(t) { pixels(card, P(t, .2, 1), 1560, 600); }
```

### Stop motion and torn paper

Two things sell it: positions change only on every second frame, and the torn edge changes a few times a second (keep it under three). A wider white shape under the colour is the torn paper showing, and a soft shadow lifts it off the page.

```js
const svg = add(stage, '<svg style="position:absolute;left:0;top:0;filter:drop-shadow(0 12px 20px rgba(16,20,38,.35))" width="1920" height="1080"><path fill="#fff" stroke="#fff" stroke-width="24" stroke-linejoin="round"/><path fill="var(--accent)"/></svg>');
const [under, over] = svg.children;
function torn(pts, amp, seed) {
  let d = '';
  pts.forEach((a, i) => {
    const b = pts[(i + 1) % pts.length], len = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.round(len / 26));
    for (let j = 0; j < n; j++) {
      const o = (hash(i * 37 + j, seed) - .5) * amp * 2;
      const x = a[0] + (b[0] - a[0]) * j / n - (b[1] - a[1]) / len * o, y = a[1] + (b[1] - a[1]) * j / n + (b[0] - a[0]) / len * o;
      d += `${d ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`;
    }
  });
  return d + 'Z';
}
const shape = [[460, 340], [1460, 320], [1440, 760], [480, 740]];
function draw(t) {
  const frame = Math.floor(t * 30 + 1e-6), held = (frame - frame % 2) / 30, tear = Math.floor(frame / 12);
  under.setAttribute('d', torn(shape, 20, tear + 91));
  over.setAttribute('d', torn(shape, 11, tear));
  svg.style.transform = `translateX(${-1600 * (1 - eo(P(held, .1, .4)))}px) rotate(-2deg)`;
}
```

### Page rip

Draw the next scene underneath. The two halves share one jagged edge.

```js
const edge = Array.from({ length: 13 }, (_, i) => `${960 + (hash(i, 7) - .5) * 110}px ${i * 90}px`).join(',');
const halves = [-1, 1].map(side => add(stage, `<div style="position:absolute;left:0;top:0;width:1920px;height:1080px;background:var(--pill);clip-path:polygon(${side < 0 ? '0 0' : '1920px 0'},${edge},${side < 0 ? '0 1080px' : '1920px 1080px'})"></div>`));
function draw(t) {
  const r = P(t, .5, .75), e = r * r * r * .85 + r * .15;
  halves.forEach((n, i) => { const s = i ? 1 : -1; n.style.transform = `translate(${s * 1250 * e}px,${160 * e}px) rotate(${s * 18 * e}deg)`; });
}
```

### Camera travels a route

The camera follows the line as it draws, and blurs in the direction it moves. Add [pins](#pin-drop) and labels to `world`, and pull back at the end to show the whole map.

```js
const view = add(stage, '<div style="position:absolute;left:0;top:0;width:1920px;height:1080px;overflow:hidden"></div>');
const world = add(view, '<div style="position:absolute;left:0;top:0;width:3600px;height:2500px;transform-origin:0 0"></div>');
const route = add(world, '<svg width="3600" height="2500"><path d="M800 1000C1300 1420 2050 1330 2700 820" fill="none" stroke="var(--accent)" stroke-width="16" stroke-linecap="round" pathLength="1" stroke-dasharray="1"/></svg>').firstElementChild;
const blur = blurrer(view);
const k = t => eio(P(t, .6, 1));
const camera = t => { const p = route.getPointAtLength(route.getTotalLength() * k(t)); return [p.x, p.y]; };
function draw(t) {
  const [x, y] = camera(t), a = camera(t - 1 / 120), b = camera(t + 1 / 120);
  route.style.strokeDashoffset = 1 - k(t);
  world.style.transform = `translate(960px,540px) scale(1.1) translate(${-x}px,${-y}px)`;
  blur((b[0] - a[0]) * 60, (b[1] - a[1]) * 60);
}
```

### Pin drop

Falls fast, squashes, settles.

```js
const pin = add(stage, '<svg style="position:absolute;left:760px;top:200px;overflow:visible" width="400" height="500" viewBox="-200 -400 400 500"><ellipse rx="40" ry="14" fill="var(--ink)" opacity=".25"/><g><path d="M0 0C-16-44-66-74-66-128a66 66 0 1 1 132 0C66-74 16-44 0 0Z" fill="var(--accent)"/><circle cy="-128" r="26" fill="#fff"/></g></svg>');
const [shadow, body] = pin.children;
function draw(t) {
  const f = P(t, .3, .26), q = Math.max(0, t - .56), squash = Math.exp(-9 * q) * Math.sin(26 * q) * .28;
  body.setAttribute('transform', `translate(0 ${-620 * (1 - f * f * f)}) scale(${1 + squash} ${1 - squash})`);
  shadow.setAttribute('transform', `scale(${.3 + .7 * f})`);
  pin.style.opacity = P(t, .3, .05);
}
```

### Balance scale

The beam's angle is a sum of damped springs, one per card that lands, so it swings naturally and any frame can be drawn on its own.

```js
const loads = [[-1, 'Your face'], [1, 'Titles'], [-1, 'Your story']].map(([side, label], i) => {
  const n = add(stage, '<div class="kt" style="padding:24px 40px;border-radius:26px;background:var(--pill);font-size:44px"></div>');
  n.textContent = label;
  return { n, side, row: i >> 1, at: .4 + i * .5 };
});
const svg = add(stage, '<svg style="position:absolute;left:0;top:0" width="1920" height="1080"><path d="M960 985V330" stroke="var(--accent)" stroke-width="14"/><path fill="none" stroke="var(--accent)" stroke-width="14" stroke-linecap="round"/></svg>');
const beam = svg.children[1];
const spring = x => x <= 0 ? 0 : 1 - Math.exp(-2.6 * x) * (Math.cos(7.5 * x) + .35 * Math.sin(7.5 * x));
function draw(t) {
  const angle = loads.reduce((a, l) => a + l.side * 8 * spring(t - l.at - .22), 0) * Math.PI / 180;
  const end = s => [960 + s * 560 * Math.cos(angle), 330 + s * 560 * Math.sin(angle)];
  beam.setAttribute('d', `M${end(-1)}L${end(1)}`);
  for (const l of loads) {
    const [x, y] = end(l.side), rest = y - 90 - l.row * 98, fall = P(t, l.at, .24);
    Object.assign(l.n.style, { left: `${x - 125}px`, top: `${lerp(rest - 520, rest, fall * fall * fall)}px`, opacity: P(t, l.at, .1) });
  }
}
```

### Ring counter

Segments fill as the number counts up. Use `font-variant-numeric: tabular-nums` on any counting number so it doesn't jitter.

```js
const R = 230, at = a => `${(R * Math.sin(a)).toFixed(1)} ${(-R * Math.cos(a)).toFixed(1)}`;
const svg = add(stage, `<svg style="position:absolute;left:680px;top:260px" width="560" height="560" viewBox="-280 -280 560 560">${Array.from({ length: 12 }, (_, i) => `<path d="M${at((i + .12) / 12 * 2 * Math.PI)}A${R} ${R} 0 0 1 ${at((i + .88) / 12 * 2 * Math.PI)}" fill="none" stroke="var(--pill)" stroke-width="54"/>`).join('')}</svg>`);
const parts = [...svg.querySelectorAll('path')];
const number = add(stage, '<div class="kt" style="left:680px;top:473px;width:560px;text-align:center;font-size:128px;font-variant-numeric:tabular-nums"></div>');
function draw(t) {
  const k = eo(P(t, .3, 1.3));
  number.textContent = `${Math.round(50 * k)}%`;
  parts.forEach((p, i) => p.setAttribute('stroke', k * 6 > i + .5 ? 'var(--accent)' : 'var(--pill)'));
}
```

### Whip-pan card rail

The position is a sum of eased steps, so the rail rests on each card and whips to the next.

```js
const view = add(stage, '<div style="position:absolute;left:0;top:0;width:1920px;height:1080px;overflow:hidden;transform:rotate(-5deg) scale(1.04)"></div>');
const lane = add(view, '<div data-check-ignore style="position:absolute;left:0;top:0;width:1920px;height:1080px"></div>'); // the next card waits off screen
const cards = ['Shoot it', 'Cut it', 'Send it'].map(label => {
  const n = add(lane, '<div class="kt" style="left:0;top:240px;width:1180px;height:600px;border-radius:48px;background:var(--accent);color:#fff;font-size:150px;text-align:center;line-height:600px"></div>');
  n.textContent = label;
  return n;
});
const blur = blurrer(lane);
const position = t => eio(P(t, 1, .7)) + eio(P(t, 2.5, .7));
function draw(t) {
  const p = position(t);
  cards.forEach((n, i) => { n.style.transform = `translateX(${370 + (i - p) * 1340}px)`; });
  blur((position(t + 1 / 120) - position(t - 1 / 120)) * 60 * 1340);
}
```

### Poster slices

Vertical strips roll from the first poster to the second, alternating direction.

```js
const N = 12, W = 1500, H = 800, sw = W / N;
const poster = (parent, bg, ink, label, cls, left, top) => {
  const n = add(parent, `<div class="kt" style="left:${left}px;top:${top}px;width:${W}px;height:${H}px;background:${bg};color:${ink};font-size:200px;text-align:center;line-height:${H}px"></div>`);
  word(n, label, cls);
};
const strips = Array.from({ length: N }, (_, i) => {
  const dir = i % 2 ? 1 : -1;
  const n = add(stage, `<div style="position:absolute;left:${210 + i * sw}px;top:140px;width:${sw + 1}px;height:${H}px;overflow:hidden"><div data-check-ignore style="position:absolute;left:0;top:0"></div></div>`);
  const reel = n.firstElementChild;
  poster(reel, 'var(--pill)', 'var(--ink)', 'Before', '', -i * sw, 0);
  poster(reel, 'var(--accent)', '#fff', 'after', 'pf', -i * sw, -dir * H);
  return { reel, dir };
});
function draw(t) {
  strips.forEach(({ reel, dir }, i) => { reel.style.transform = `translateY(${dir * H * eio(P(t, .8 + i * .045, .75))}px)`; });
}
```

### Windows into a folder

Old computers open windows in steps, not smoothly. Then everything arcs into one place.

```js
const step = (k, n) => Math.ceil(k * n) / n;
const windows = Array.from({ length: 12 }, (_, i) => {
  const x = 60 + hash(i, 4) * 1380, y = 40 + hash(i, 6) * 660;
  const n = add(stage, '<div data-check-ignore class="kt" style="width:420px;height:300px;border:5px solid var(--ink);border-radius:14px;background:#fff;font-size:34px;line-height:64px;padding-left:20px;box-shadow:10px 10px 0 var(--ink)"></div>');
  n.textContent = `idea-${i + 1}.txt`;
  Object.assign(n.style, { left: `${x}px`, top: `${y}px` });
  return { n, x, y, at: .2 + i * .12 };
});
const folder = add(stage, '<svg style="position:absolute;left:780px;top:670px" width="360" height="260" viewBox="0 0 360 260"><path d="M10 40q0-30 30-30h90l34 36h156q30 0 30 30v144q0 30-30 30H40q-30 0-30-30Z" fill="var(--accent)" stroke="var(--ink)" stroke-width="8" stroke-linejoin="round"/></svg>');
function draw(t) {
  folder.style.opacity = P(t, 1.9, .2);
  windows.forEach(({ n, x, y, at }, i) => {
    const k = step(P(t, at, .16), 4), s = eio(P(t, 2.2 + i * .035, .55));
    n.style.opacity = k > 0 && s < 1 ? 1 : 0;
    n.style.transform = k === 1 && s === 0 ? 'none' : `translate(${(750 - x) * s}px,${(650 - y) * s - 260 * Math.sin(Math.PI * s)}px) rotate(${s * (i % 2 ? 60 : -60)}deg) scale(${k * (1 - .95 * s)})`;
  });
}
```

### Jump-cut captions

One phrase at a time, the spoken word highlighted, the rest waiting at low opacity. If the page draws the footage, add a small push-in on each cut: a different scale per phrase.

```js
const phrases = [['Every cut', .2], ['has to earn', 1.5], ['its place', 2.9]].map(([text, at]) => {
  const n = add(stage, '<div class="kt" style="left:130px;top:460px;font-size:120px"></div>');
  return { n, at, words: text.split(' ').map((w, i) => { if (i) n.append(' '); return word(n, w); }) };
});
function draw(t) {
  phrases.forEach((p, i) => {
    const end = phrases[i + 1]?.at ?? Infinity;
    p.n.style.opacity = t >= p.at && t < end ? 1 : 0;
    p.words.forEach((n, j) => {
      const at = p.at + j * .35, now = t >= at && (j === p.words.length - 1 || t < at + .35);
      n.style.opacity = t >= at ? 1 : .32;
      n.style.background = now ? 'var(--pill)' : 'transparent';
      const q = P(t, at, .16);
      n.style.transform = q > 0 && q < 1 ? `scale(${1 + .1 * Math.sin(Math.PI * q)})` : 'none';
    });
  });
}
```

### Ripple cut

The cut pieces lift out and everything after them closes the gap.

```js
let x = 0;
const parts = [[5, true], [2, false], [6, true], [2, false], [4, true]].map(([w, keep], i) => {
  const n = add(stage, `<div style="position:absolute;top:460px;height:160px;border-radius:14px;background:var(${keep ? '--accent' : '--ink'})"></div>`);
  const part = { n, x, w, keep, at: keep ? 0 : .8 + i * .5 };
  x += w;
  return part;
});
function draw(t) {
  let removed = 0;
  for (const p of parts) {
    const k = p.keep ? 0 : eio(P(t, p.at, .4));
    Object.assign(p.n.style, { left: `${200 + (p.x - removed) * 80}px`, width: `${Math.max(0, p.w * 80 * (1 - k) - 6)}px`, opacity: 1 - k, transform: `translateY(${-70 * k}px)` });
    removed += p.w * k;
  }
}
```

### Letters fly in and wave

Each letter starts somewhere else and lands in its place in the line; a wave then runs through.

```js
const line = add(stage, '<div class="kt" style="left:0;top:380px;width:1920px;text-align:center;font-size:260px"></div>');
const letters = [...'it moves'].map(c => word(line, c));
letters.forEach(n => { n.style.willChange = 'transform'; }); // they never stop moving
function draw(t) {
  letters.forEach((n, i) => {
    const k = eio(P(t, .2 + i * .05, .85)), away = 1 - k, a = 2.4 * i + .4;
    const wave = Math.sin(t * 5 - i * .6) * P(t, 1.9, .5);
    n.style.opacity = P(t, .1, .15);
    n.style.transform = `translate(${Math.cos(a) * 600 * away}px,${Math.sin(a) * 340 * away - 26 * wave}px) rotate(${(hash(i, 6) - .5) * 300 * away}deg) scaleY(${1 + .1 * wave})`;
  });
}
```

### Zoom through a letter

Push into the hole of an "o" until its background colour fills the frame, and start the next scene on that colour. Measure inside `draw`: at load the font may not be ready.

```js
const line = add(stage, '<div class="kt" style="left:0;top:300px;width:1920px;text-align:center;font-size:420px;font-weight:800"></div>');
line.append('l');
const o = word(line, 'o');
line.append('ud');
line.dataset.checkIgnore = '';
function draw(t) {
  const x = o.offsetLeft + o.offsetWidth / 2, y = o.offsetTop + o.offsetHeight * .6;
  const p = P(t, .8, 1.3), m = eio(P(t, .7, 1.1));
  line.style.transformOrigin = `${x}px ${y}px`;
  line.style.transform = `translate(${(960 - x) * m}px,${(240 - y) * m}px) scale(${Math.exp(4.4 * Math.pow(p, 1.7))})`;
}
```

### Falling discs

A simulation can't be stepped from the previous frame, because `render.py` films segments in parallel and starts in the middle of the video. Run it once at load with a fixed time step, store the positions, and look them up.

```js
const balls = [...'LETITDROP'].map((c, i) => ({ c, r: 70 + 40 * hash(i, 3), x: 300 + 1300 * hash(i, 9), y: -150 - i * 90, vx: 160 * (hash(i, 6) - .5), vy: 0 }));
const frames = [], h = 1 / 240;
for (let s = 0; s <= 4 * 240; s++) {
  if (s % 8 === 0) frames.push(balls.map(b => [b.x, b.y]));
  for (const b of balls) {
    b.vy += 2600 * h; b.x += b.vx * h; b.y += b.vy * h;
    if (b.y > 1000 - b.r) { b.y = 1000 - b.r; b.vy *= -.34; b.vx *= .99; }
    if (b.x < b.r || b.x > 1920 - b.r) { b.x = clamp(b.x, b.r, 1920 - b.r); b.vx *= -.3; }
  }
  for (let i = 0; i < balls.length; i++) for (let j = i + 1; j < balls.length; j++) {
    const a = balls[i], b = balls[j], dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy), push = (a.r + b.r - d) / 2;
    if (push > 0 && d) { a.x -= dx / d * push; a.y -= dy / d * push; b.x += dx / d * push; b.y += dy / d * push; a.vy *= .98; b.vy *= .98; }
  }
}
const discs = balls.map(b => { const n = add(stage, `<div data-check-ignore class="kt" style="left:0;top:0;width:${2 * b.r}px;height:${2 * b.r}px;line-height:${2 * b.r}px;border-radius:50%;background:var(--accent);color:#fff;text-align:center;font-size:${b.r * 1.1}px"></div>`); n.textContent = b.c; return n; });
function draw(t) {
  const u = clamp(t, 0, 3.9) * 30, f = Math.floor(u);
  discs.forEach((n, i) => {
    const a = frames[f][i], b = frames[f + 1][i];
    n.style.transform = `translate(${lerp(a[0], b[0], u - f) - balls[i].r}px,${lerp(a[1], b[1], u - f) - balls[i].r}px)`;
  });
}
```

### Brush-stroke wipe

Wide strokes with uneven widths paint the last card. Then bring the end words up over it.

```js
const svg = add(stage, `<svg style="position:absolute;left:0;top:0" width="1920" height="1080">${Array.from({ length: 48 }, (_, i) => {
  const y = i * 23, ends = ['-60 ' + (y + 22), '1980 ' + (y - 12)];
  if (Math.floor(i / 12) % 2) ends.reverse();
  return `<path d="M${ends[0]}Q960 ${y - 30} ${ends[1]}" fill="none" stroke="var(--accent)" stroke-width="${38 + 14 * hash(i, 2)}" stroke-linecap="round" pathLength="1" stroke-dasharray="1 2"/>`;
}).join('')}</svg>`);
const strokes = [...svg.children];
function draw(t) {
  strokes.forEach((n, i) => {
    const k = P(t, .2 + Math.floor(i / 12) * .17 + .12 * hash(i, 5), .3);
    n.style.strokeDashoffset = 1 - eo(k);
    n.style.opacity = k > 0 ? 1 : 0;
  });
}
```

## Talking head

- **Text goes on the side opposite the speaker.** Speaker on the right, headline on the left. In 9:16, the camera is on top and the text underneath.
- **`compose` puts the take on top of the page** inside the camera box ([step 5](../SKILL.md#5-put-the-talking-head-in)), so anything you draw inside the box is hidden. Put type beside the box.
- **Type over the speaker** works only when the page draws the footage itself. Darken that side a little behind the words.
- **Type behind the speaker needs a cut-out** (the person on a transparent background) layered above the words. Without one the type passes in front of them, so plan it that way or keep it off their face.
- **Keep the speaker moving through cuts:** switch between a wide and a close crop on a phrase boundary, not in the middle of a word.

## Pitfalls

- **Quote every SVG attribute in a template string.** `<circle r=11/>` reads the radius as `11/`, and the circle silently disappears.
- **Look at rendered frames after every edit** (`render.py sheet`, or `stills` at the times you changed). `check` can't see a missing shape, a clipped letter or a frame that looks wrong.
- **Keep flashing and style flicker under 3 changes a second.** Strobes, rapid colour swaps and a word cycling through fonts can trigger seizures.
- **Set every property from `t`.** A `+=` or a running counter makes the frame depend on the frames before it.
- **Use `transform: none` for text at rest** after it has scaled or turned. Chrome can otherwise draw its edges differently depending on the frame before, which `check` reports as non-deterministic. Text that never comes to rest (a wave) needs `will-change: transform` instead.
- **Type that leaves the frame on purpose** (huge words, zooms, scrolling rows) needs `data-check-ignore`, or `check` reports it. It also switches off the contrast check for that element and its children, so check those colours on a resting one.
- **Never copy the video that inspired you:** techniques are fair to learn, but its footage, face, name, art and wording are not yours.
