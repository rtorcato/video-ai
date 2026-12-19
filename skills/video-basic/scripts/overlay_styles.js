/* Overlay styles engine: five themed overlays over real footage (word caption with voice waveform, screen inset,
 * lower third, ring-icon diagram, chapter title). One timeline, any theme: a theme file only registers its look.
 *
 *   <script src="overlay_styles.js"></script>
 *   <script src="overlay_style_graphite.js"></script>     // registers the "graphite" theme (style A)
 *   const OV = OverlayStyles.create({ host, W, H, config: BEATS.overlayStyle });
 *   function render(t){ return OV.draw(t); }              // returns a promise: it waits for the footage frame
 *
 * Everything is a pure function of t (seconds): no CSS transitions, timers or Date.now(), so frame-by-frame capture
 * stays deterministic. Config (the `overlayStyle` object in beats.json; times are seconds from the start of the video):
 *
 *   { "style": "graphite", "fps": 30, "duration": 42, "punch": 1.5,
 *     "fade": { "in": 0.4, "out": 0.6 },                    // optional fade from/to black
 *     "minGap": 8,                                          // lint: least clean talking head between overlays (default 8 s)
 *     "footage": { "frames": "src/%05d.jpg", "fps": 30, "count": 1260 },   // or { "image": "shot.jpg" }
 *     "rms": [ ... ], "rmsFps": 30,                         // voice level per frame, from scripts/overlay_rms.py
 *     "segments": [
 *       { "type": "lower",   "start": 1,  "end": 5.5,  "framing": 50, "name": "Guest Name", "role": "Role or title", "tag": "EP 14" },
 *       { "type": "caption", "start": 9,  "end": 14.5, "framing": 0,  "label": "Live caption",
 *         "words": [ { "at": 9.45, "w": "So" }, { "at": 10.07, "w": "what" }, { "at": 11.3, "w": "changes?", "key": true } ] },
 *       { "type": "inset",   "start": 18, "end": 23.5, "framing": 100, "image": "screen.png", "url": "app.example/report",
 *         "badge": { "value": "+3.5%", "label": "since May" } },
 *       { "type": "diagram", "start": 27, "end": 32.5, "framing": 0, "kicker": "How it works", "title": "Three steps", "accent": "one path",
 *         "nodes": [ { "icon": "plan", "label": "Research" }, { "icon": "doc", "label": "Apply" }, { "icon": "home", "label": "Arrive" } ] },
 *       { "type": "chapter", "start": 36, "end": 39.6, "framing": 50, "index": "02", "total": "05", "lines": ["The numbers", "behind it"], "label": "Chapter two · 04:12" }
 *     ] }
 *
 * `framing` re-composes the punched-in footage: 0 pushes the speaker to the right (overlay on the left), 100 to the
 * left, 50 centres. `punch` is the zoom: 1.5 hides burned-in subtitles; use 1.15 to 1.25 for footage without them.
 * Timing the engine expects (lint() warns, it never blocks): one overlay at a time, 3-6 s each, 8-15 s of clean
 * talking head between them, at most 7 words per caption card.
 */
;(() => {
	// A glass card with text must stay at or above this alpha: violet text on a white wall is 4.73:1 at .84, 3.3:1 at .74.
	var GLASS_MIN = 0.84
	var TYPES = ['lower', 'caption', 'inset', 'diagram', 'chapter']
	var themes = {}

	var clamp = (v, a, b) => Math.max(a === undefined ? 0 : a, Math.min(b === undefined ? 1 : b, v))
	var eo = (p) => 1 - (1 - clamp(p)) ** 3 // ease-out cubic
	var eio = (p) => {
		p = clamp(p)
		return p < 0.5 ? 4 * p * p * p : 1 - (-2 * p + 2) ** 3 / 2
	}
	var back = (p) => {
		p = clamp(p)
		var c = 1.5
		return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2
	}
	// Enter 350 ms ease-out, exit 200 ms. u is seconds since the overlay started, d its length.
	function env(u, d, inT, outT) {
		inT = inT === undefined ? 0.35 : inT
		outT = outT === undefined ? 0.2 : outT
		var e = eo(u / inT),
			o = clamp((u - (d - outT)) / outT)
		return { e: e, o: o, v: e * (1 - o) }
	}

	function theme(name, def) {
		if (def.glass && def.glass.a < GLASS_MIN) {
			throw new Error(
				`theme "${name}": glass opacity ${def.glass.a} is below ${GLASS_MIN}; text on it would fail WCAG AA`
			)
		}
		themes[name] = def
	}

	// Timing and size checks. Returns warnings, an empty array when the timeline follows the rules.
	function lint(cfg) {
		var w = [],
			segs = (cfg.segments || []).slice().sort((a, b) => a.start - b.start)
		segs.forEach((s, i) => {
			var tag = `segments[${i}] (${s.type})`
			if (TYPES.indexOf(s.type) < 0) w.push(`${tag}: unknown type, use ${TYPES.join(', ')}`)
			if (!(s.end > s.start)) w.push(`${tag}: end must be after start`)
			else if (s.end - s.start < 3 || s.end - s.start > 6)
				w.push(`${tag}: holds ${(s.end - s.start).toFixed(1)} s, aim for 3-6 s`)
			if (s.type === 'caption' && (s.words || []).length > 7)
				w.push(`${tag}: ${s.words.length} words, keep a card to about 7`)
			var n = segs[i + 1]
			if (n) {
				if (n.start < s.end) w.push(`${tag}: overlaps the next overlay, only one at a time`)
				else if (n.start - s.end < (cfg.minGap || 8) || n.start - s.end > 15)
					w.push(
						`${tag}: ${(n.start - s.end).toFixed(1)} s of clean talking head before the next, aim for ${cfg.minGap || 8}-15 s`
					)
			}
		})
		return w
	}

	// Neutral placeholder app for an inset with no screen recording.
	function placeholderScreen(u, url) {
		var k = eo((u - 0.4) / 1),
			draw = eo((u - 0.5) / 1.3)
		return `<div class="app"><div class="bar"><i></i><i></i><i></i><div class="url">${url || 'placeholder.app/monthly'}</div></div>
<div class="body"><div class="kpi"><b>Average</b><span>${Math.round(2450 * k)}</span></div><div class="kpi"><b>Change</b><span>+${(3.5 * k).toFixed(1)}%</span></div><div class="kpi"><b>Listings</b><span>18.2k</span></div>
<div class="chart"><b>Placeholder metric, last 12 months</b>
<svg viewBox="0 0 600 190" width="100%" height="88%" preserveAspectRatio="none"><g stroke="#E3E5E9" stroke-width="1"><line x1="0" y1="40" x2="600" y2="40"/><line x1="0" y1="100" x2="600" y2="100"/><line x1="0" y1="160" x2="600" y2="160"/></g>
<polyline fill="none" stroke="#3B6FD8" stroke-width="4" stroke-linejoin="round" pathLength="100" stroke-dasharray="${draw * 100} 100" points="0,150 55,140 110,146 165,120 220,126 275,104 330,110 385,84 440,90 495,60 550,66 600,38"/></svg></div></div></div>`
	}

	var BASE_CSS =
		'.ovs{position:absolute;inset:0;overflow:hidden;background:#000}' +
		'.ovs *{box-sizing:border-box;margin:0;padding:0}' +
		'.ovs svg{display:block}.ovs .abs{position:absolute}' +
		'.ovs-bg{position:absolute;top:0;transform-origin:50% 30%}' +
		'.ovs-ov{position:absolute;inset:0}' +
		'.ovs-fade{position:absolute;inset:0;background:#000;pointer-events:none}' +
		'.ovs .app{width:100%;height:100%;background:#F5F6F8;font-family:"Inter Tight",sans-serif;color:#1B1D22;display:flex;flex-direction:column}' +
		'.ovs .app .bar{height:44px;background:#E6E8EC;display:flex;align-items:center;gap:8px;padding:0 16px}' +
		'.ovs .app .bar i{width:12px;height:12px;border-radius:50%;background:#C5C9D0}' +
		'.ovs .app .bar .url{margin-left:18px;flex:1;height:26px;border-radius:7px;background:#fff;font:500 14px "IBM Plex Mono";color:#40444C;display:flex;align-items:center;padding:0 12px}' +
		'.ovs .app .body{flex:1;padding:28px 32px;display:grid;grid-template-columns:1fr 1fr 1fr;grid-template-rows:auto 1fr;gap:18px}' +
		'.ovs .app .kpi{background:#fff;border-radius:10px;padding:16px 18px;border:1px solid #E3E5E9}' +
		'.ovs .app .kpi b{display:block;font:500 13px "Inter Tight";color:#6B7079;letter-spacing:.02em;text-transform:uppercase}' +
		'.ovs .app .kpi span{font:700 34px "Inter Tight";letter-spacing:-.02em}' +
		'.ovs .app .chart{grid-column:1/4;background:#fff;border-radius:10px;border:1px solid #E3E5E9;padding:16px 18px}' +
		'.ovs .app .chart b{font:600 15px "Inter Tight";color:#40444C}'

	function create(o) {
		var cfg = o.config || {},
			name = o.style || cfg.style,
			th = themes[name]
		if (!th)
			throw new Error(
				`overlay style "${name}" is not registered; load its overlay_style_*.js after overlay_styles.js`
			)
		var W = o.W,
			H = o.H,
			fps = cfg.fps || 30,
			punch = cfg.punch || 1.5,
			rms = cfg.rms || [],
			rmsFps = cfg.rmsFps || fps,
			segs = (cfg.segments || []).slice().sort((a, b) => a.start - b.start),
			fade = cfg.fade || {},
			foot = cfg.footage || {}

		if (!document.getElementById('ovs-css')) {
			let st = document.createElement('style')
			st.id = 'ovs-css'
			document.head.appendChild(st)
		}
		document.getElementById('ovs-css').textContent = BASE_CSS + th.css
		var root = document.createElement('div')
		root.className = `ovs ovs-${name}`
		root.innerHTML =
			'<img class="ovs-bg" alt=""><div class="ovs-ov"></div><div class="ovs-fade"></div>'
		o.host.appendChild(root)
		var bg = root.querySelector('.ovs-bg'),
			ov = root.querySelector('.ovs-ov'),
			fd = root.querySelector('.ovs-fade')
		bg.style.width = `${W * punch}px`
		bg.style.height = `${H * punch}px`
		if (!foot.frames && !foot.image) {
			// No footage: a flat placeholder scene.
			bg.style.display = 'none'
			root.style.background = '#2b3550'
		}

		// Voice level 0..1 at a video frame (rmsFps), shaped so quiet speech still moves the bars.
		function level(f) {
			// No audio level given (a template or a silent test): a deterministic speech-like wobble.
			if (!rms.length) return clamp(0.5 + 0.28 * Math.sin(f * 0.9) + 0.22 * Math.sin(f * 0.37 + 1))
			var v = rms[clamp(Math.round(f), 0, Math.max(0, rms.length - 1))] || 0
			return clamp(Math.sqrt(v / 0.05))
		}
		function framePath(t) {
			var n = foot.count || Infinity,
				i = Math.min(n, Math.max(1, Math.round(t * (foot.fps || fps)) + 1))
			return foot.frames
				? foot.frames.replace(/%0(\d)d/, (_, w) => String(i).padStart(+w, '0'))
				: foot.image || ''
		}

		var E = {
			clamp: clamp,
			eo: eo,
			eio: eio,
			back: back,
			env: env,
			level: level,
			placeholderScreen: placeholderScreen,
			rmsFps: rmsFps,
			frame: (t) => framePath(t),
			W: W,
			H: H,
		}
		E.cardStyle = (u, d, rise) => {
			var e = env(u, d)
			return `opacity:${e.v};transform:translateY(${(1 - e.e) * (rise === undefined ? 12 : rise) - e.o * 6}px)`
		}
		E.blurIn = (u, t0, dur) => {
			var p = eo((u - t0) / (dur || 0.35))
			return `opacity:${p};filter:blur(${(1 - p) * 8}px);transform:translateY(${(1 - p) * 10}px)`
		}

		return {
			warnings: lint(cfg),
			duration: cfg.duration || (segs.length ? segs[segs.length - 1].end + 3 : 0),
			draw: (t) => {
				var x = 50,
					html = '',
					chapter = 0
				segs.forEach((s) => {
					var fr = s.framing === undefined ? 50 : s.framing
					x += (fr - 50) * (eio((t - (s.start - 0.25)) / 0.5) - eio((t - (s.end - 0.1)) / 0.5))
					if (t >= s.start && t < s.end + 0.001) {
						let u = t - s.start,
							d = s.end - s.start,
							f = Math.round(t * rmsFps)
						html += th.components[s.type]({ u: u, d: d, t: t, f: f, seg: s, E: E })
						if (s.type === 'chapter')
							chapter = eo(u / 0.45) * (1 - eio(clamp((u - (d - 0.35)) / 0.35)))
					}
				})
				bg.style.left = `${-(W * punch - W) * (x / 100)}px`
				var fx = th.footageFx(chapter)
				bg.style.filter = fx.filter
				bg.style.transform = `scale(${fx.scale})`
				ov.innerHTML = html
				fd.style.opacity =
					(fade.in ? clamp(1 - t / fade.in) : 0) +
					(fade.out && cfg.duration ? clamp((t - (cfg.duration - fade.out)) / fade.out) : 0)
				var src = framePath(t)
				if (src && bg.getAttribute('src') !== src) {
					bg.setAttribute('src', src)
					return bg.decode().catch(() => {})
				}
				return Promise.resolve()
			},
		}
	}

	window.OverlayStyles = {
		create: create,
		theme: theme,
		lint: lint,
		GLASS_MIN: GLASS_MIN,
		helpers: { clamp: clamp, eo: eo, eio: eio, back: back, env: env },
	}
})()
