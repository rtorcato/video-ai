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
 * Two more overlays show outside material (see docs/CLIPS.md and docs/OVERLAY-STYLES.md):
 *       { "type": "clip", "start": 20, "end": 25, "layout": "full", "clip": "server-hall",   // a clips.json id, or give the fields below
 *         "credit": "Apple Event, 2007", "licence": "fair-use-claim", "clipAudio": "mute",   // credit is required: no credit, no render
 *         "frames": { "frames": "clip/%05d.jpg", "fps": 30, "count": 150 } },              // or "image"; none draws a placeholder picture
 *       { "type": "source", "start": 30, "end": 36, "kind": "article", "source": "Example News, 12 Oct 2026",   // source line is required
 *         "image": "article.png", "highlights": [[120, 340, 520, 44]],                      // boxes [x, y, w, h] in image pixels
 *         "headline": "...", "paragraphs": ["..."], "highlights": ["on a laptop"] },         // no image: a neutral page, phrases to mark
 *       { "type": "source", "kind": "quote", "text": "...", "highlights": ["a phrase"], "org": "...", "date": "...", "who": "...", "source": "..." }
 * `config.clips` may hold the clips array of clips.json; a clip segment with `"clip": "<id>"` takes `credit` and `licence` from it.
 *
 * `framing` re-composes the punched-in footage: 0 pushes the speaker to the right (overlay on the left), 100 to the
 * left, 50 centres. `punch` is the zoom: 1.5 hides burned-in subtitles; use 1.15 to 1.25 for footage without them.
 * Timing the engine expects (lint() warns, it never blocks): one overlay at a time, 3-6 s each, 8-15 s of clean
 * talking head between them, at most 7 words per caption card.
 */
;(() => {
	// A glass card with text must stay at or above this alpha: violet text on a white wall is 4.73:1 at .84, 3.3:1 at .74.
	var GLASS_MIN = 0.84
	var TYPES = ['lower', 'caption', 'inset', 'diagram', 'chapter', 'clip', 'source']
	var CLIP_MAX = 8 // a clip longer than this earns a warning (3-8 s, default 5)
	var SOURCE_MIN = 4,
		SOURCE_MAX = 8
	var MAX_HIGHLIGHTS = 2
	var QUOTE_WORDS = 30
	var LAND = 0.35 // the card has landed after the 350 ms entry; highlights start 600 ms later
	var LICENCE = {
		own: 'Own footage',
		Pexels: 'Pexels licence',
		Pixabay: 'Pixabay licence',
		CC0: 'CC0',
		PD: 'Public domain',
		'US-Gov': 'US government work',
		'fair-use-claim': 'Fair use · commentary',
	}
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

	// The text a licence tag shows. A `licenceLabel` on the segment wins.
	function licenceLabel(l) {
		if (!l) return ''
		if (LICENCE[l]) return LICENCE[l]
		var m = /^CC-BY(-SA)?-(.+)$/.exec(l)
		return m ? `CC BY${m[1] ? '-SA' : ''} ${m[2]}` : l
	}
	// A clip segment with `"clip": "<id>"` takes credit and licence from clips.json (config.clips); its own fields win.
	function resolve(seg, cfg) {
		var r = Object.assign({}, seg)
		if (seg.type === 'clip' && seg.clip) {
			const c = (cfg.clips || []).find((x) => x.id === seg.clip)
			if (c) {
				if (r.credit === undefined) r.credit = c.credit
				if (r.licence === undefined) r.licence = c.licence
				// "Archive" and "Own footage" would be wrong on screen for a file an AI tool made.
				if (c.source === 'generated') {
					r.generated = true
					if (r.licenceLabel === undefined && r.licence === 'own') r.licenceLabel = 'AI generated'
				}
			}
		}
		if (seg.type === 'source') {
			r.highlights = seg.highlights || (seg.highlight === undefined ? [] : [].concat(seg.highlight))
			r.kind = seg.kind || 'article'
		}
		if (seg.type === 'clip') r.layout = seg.layout || 'full'
		return r
	}
	var words = (t) =>
		String(t || '')
			.split(/\s+/)
			.filter(Boolean).length
	// Seconds a source card should be up: 2 s plus 0.35 s a word of the highlighted sentence, 4-8 s in all.
	function sourceHold(seg) {
		var n = words(
			seg.sentence || (seg.highlights || []).filter((h) => typeof h === 'string').join(' ')
		)
		return Math.min(SOURCE_MAX, Math.max(SOURCE_MIN, 2 + 0.35 * n))
	}
	// Hard rules. A timeline that breaks one does not render: create() throws with every reason.
	function validate(cfg) {
		var e = []
		;(cfg.segments || []).forEach((raw, i) => {
			var s = resolve(raw, cfg),
				tag = `segments[${i}] (${s.type})`
			if (s.type === 'clip') {
				if (!String(s.credit || '').trim())
					e.push(`${tag}: no credit. A clip is shown with its credit; no credit, no render`)
				if (['full', 'inset'].indexOf(s.layout) < 0)
					e.push(`${tag}: layout must be "full" or "inset"`)
				if (s.clip && !(cfg.clips || []).some((x) => x.id === s.clip) && !s.credit)
					e.push(`${tag}: clip "${s.clip}" is not in config.clips`)
			}
			if (s.type === 'source') {
				if (!String(s.source || '').trim())
					e.push(`${tag}: no source line. A source card always shows where it is from`)
				if (['article', 'quote'].indexOf(s.kind) < 0)
					e.push(`${tag}: kind must be "article" or "quote"`)
				if (s.highlights.length > MAX_HIGHLIGHTS)
					e.push(`${tag}: ${s.highlights.length} highlights, at most ${MAX_HIGHLIGHTS} per card`)
				const body = s.kind === 'quote' ? [s.text || ''] : s.paragraphs || []
				if (s.kind === 'quote' && !String(s.text || '').trim())
					e.push(`${tag}: a quote needs its text`)
				s.highlights.forEach((h) => {
					if (typeof h === 'string' && !body.some((b) => String(b).indexOf(h) >= 0))
						e.push(`${tag}: highlight "${h}" is not in the text`)
					if (
						typeof h !== 'string' &&
						!(Array.isArray(h) && h.length === 4 && h.every(Number.isFinite))
					)
						e.push(`${tag}: a box highlight is [x, y, w, h] in image pixels`)
					if (typeof h !== 'string' && s.kind === 'article' && !s.image)
						e.push(`${tag}: a box highlight needs the screenshot (image)`)
				})
				if (s.kind === 'article' && !s.image && !(s.paragraphs || []).length)
					e.push(`${tag}: an article card needs a screenshot (image) or paragraphs of page text`)
			}
		})
		return e
	}
	// What to do with the clip's own sound under the voice: muted by default, or ducked to -18 dB.
	function audioPlan(cfg) {
		return (cfg.segments || [])
			.filter((s) => s.type === 'clip')
			.map((s) => ({
				start: s.start,
				end: s.end,
				clip: s.clip || null,
				mode: s.clipAudio === 'duck' ? 'duck' : 'mute',
				gainDb: s.clipAudio === 'duck' ? -18 : null,
			}))
	}

	// Neutral placeholder pictures for a clip with no footage: flat shapes, drawn by us, no outside material.
	function placeholderClip(u, kind) {
		var m = Math.sin(u * 0.9)
		var body =
			kind === 'inset'
				? `<rect width="1920" height="1080" fill="#7A644B"/><path d="M0 120 L1920 60 L1920 0 L0 0Z" fill="#55704A"/><path d="M0 1000 L1920 1040 L1920 1080 L0 1080Z" fill="#55704A"/>
<g stroke="#3F3A35" stroke-width="34"><line x1="0" y1="150" x2="1920" y2="130"/><line x1="0" y1="975" x2="1920" y2="985"/><line x1="110" y1="0" x2="110" y2="1080"/><line x1="1840" y1="0" x2="1840" y2="1080"/></g>
${[0, 1, 2, 3].map((r) => [0, 1, 2, 3, 4, 5, 6].map((c) => ((r * 7 + c) % 5 === 3 ? '' : `<rect x="${160 + c * 240}" y="${182 + r * 200}" width="180" height="130" fill="#3B342C"/><rect x="${150 + c * 240}" y="${170 + r * 200}" width="180" height="130" fill="${(r + c) % 3 === 0 ? '#9AA0A8' : '#D3D6DB'}"/>`)).join('')).join('')}
<g stroke="#E8B23A" stroke-width="6"><line x1="${1370 + 40 * m}" y1="760" x2="1700" y2="620"/><line x1="560" y1="420" x2="${820 + 30 * m}" y2="300"/></g>`
				: `<rect width="1920" height="1080" fill="#06080D"/><rect x="330" y="110" width="1260" height="600" rx="6" fill="#16264A"/><rect x="330" y="110" width="1260" height="600" rx="6" fill="none" stroke="#22355E" stroke-width="4"/>
<circle cx="700" cy="380" r="110" fill="#4F7BE8"/><rect x="860" y="270" width="220" height="220" rx="44" fill="#3FBF8A"/><path d="M1220 270 L1340 490 L1100 490Z" fill="#E8A23F"/>
<rect x="610" y="550" width="180" height="16" rx="8" fill="#9DB2E0"/><rect x="880" y="550" width="180" height="16" rx="8" fill="#9DB2E0"/><rect x="1130" y="550" width="180" height="16" rx="8" fill="#9DB2E0"/>
<rect y="760" width="1920" height="320" fill="#0B0D13"/><rect y="756" width="1920" height="6" fill="#1A1E2A"/><ellipse cx="1110" cy="905" rx="360" ry="58" fill="#1A1E29"/>
<g fill="#030406" transform="translate(${30 * m} 0)"><circle cx="1110" cy="600" r="40"/><path d="M1052 650 Q1110 628 1168 650 L1182 800 L1150 800 L1146 900 L1120 900 L1112 812 L1104 900 L1076 900 L1072 800 L1040 800Z"/></g>`
		return `<div style="position:relative;width:100%;height:100%"><svg viewBox="0 0 1920 1080" width="100%" height="100%" preserveAspectRatio="xMidYMid slice">${body}</svg><div style="position:absolute;right:16px;bottom:12px;background:#0B0B0B;color:#FFFFFF;font:500 18px 'IBM Plex Mono',monospace;padding:5px 10px">PLACEHOLDER PICTURE · NOT REAL FOOTAGE</div></div>`
	}

	// A neutral web page for an article card with no screenshot, same in every style (the tool never restyles a page).
	function placeholderPage(seg, mark) {
		var paras = (seg.paragraphs || []).map((p) => `<p>${mark(p)}</p>`).join('')
		return `<div class="web"><div class="bar"><i></i><i></i><i></i><div class="url">${esc(seg.url || 'examplenews.com/article')}</div></div>
<div class="mast">${esc((seg.outlet || 'Example News').toUpperCase())}<span>${esc(seg.date || '')}</span></div>
<div class="art"><div class="sec">${esc((seg.section || '').toUpperCase())}</div><h1>${esc(seg.headline || '')}</h1><div class="by">${esc(seg.byline || '')}</div>${paras}
<span class="ph" style="width:94%"></span><span class="ph" style="width:70%"></span></div></div>`
	}
	function esc(s) {
		return String(s === undefined ? '' : s).replace(
			/[&<>"]/g,
			(m) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[m]
		)
	}

	// Timing and size checks. Returns warnings, an empty array when the timeline follows the rules.
	function lint(cfg) {
		var w = [],
			segs = (cfg.segments || []).slice().sort((a, b) => a.start - b.start)
		segs.forEach((s, i) => {
			var tag = `segments[${i}] (${s.type})`
			if (TYPES.indexOf(s.type) < 0) w.push(`${tag}: unknown type, use ${TYPES.join(', ')}`)
			if (!(s.end > s.start)) w.push(`${tag}: end must be after start`)
			else if (s.type === 'clip') {
				if (s.end - s.start > CLIP_MAX)
					w.push(
						`${tag}: runs ${(s.end - s.start).toFixed(1)} s, keep a clip to ${CLIP_MAX} s or less`
					)
				else if (s.end - s.start < 3)
					w.push(`${tag}: runs ${(s.end - s.start).toFixed(1)} s, aim for 3-${CLIP_MAX} s`)
			} else if (s.type === 'source') {
				const r = resolve(s, cfg),
					hold = sourceHold(r),
					len = s.end - s.start
				if (len < SOURCE_MIN || len > SOURCE_MAX)
					w.push(`${tag}: holds ${len.toFixed(1)} s, aim for ${SOURCE_MIN}-${SOURCE_MAX} s`)
				else if (len < hold - 0.5)
					w.push(
						`${tag}: holds ${len.toFixed(1)} s, the highlighted sentence needs about ${hold.toFixed(1)} s`
					)
				if (r.kind === 'quote' && words(r.text) > QUOTE_WORDS)
					w.push(`${tag}: ${words(r.text)} words, keep a quote to about ${QUOTE_WORDS}`)
			} else if (s.end - s.start < 3 || s.end - s.start > 6)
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
		return `<div class="app"><div class="bar"><i></i><i></i><i></i><div class="url">${esc(url || 'placeholder.app/monthly')}</div></div>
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
		'.ovs .app .chart b{font:600 15px "Inter Tight";color:#40444C}' +
		// The neutral article page a source card shows when there is no screenshot: the same in every style.
		".ovs .web{width:100%;height:100%;background:#FFFFFF;color:#1B1D22;font-family:'IBM Plex Sans',sans-serif;display:flex;flex-direction:column}" +
		'.ovs .web .bar{height:44px;background:#E6E8EC;display:flex;align-items:center;gap:8px;padding:0 16px;flex:none}' +
		'.ovs .web .bar i{width:12px;height:12px;border-radius:50%;background:#C5C9D0}' +
		".ovs .web .bar .url{margin-left:18px;flex:1;height:26px;border-radius:7px;background:#fff;font:500 14px 'IBM Plex Mono';color:#6B7079;display:flex;align-items:center;padding:0 12px}" +
		".ovs .web .mast{display:flex;justify-content:space-between;align-items:center;padding:18px 44px;border-bottom:1px solid #E3E5E9;font:700 22px 'IBM Plex Sans';letter-spacing:.12em;flex:none}" +
		".ovs .web .mast span{font:500 14px 'IBM Plex Sans';letter-spacing:.04em;color:#6B7079}" +
		'.ovs .web .art{padding:30px 44px;overflow:hidden}' +
		".ovs .web .sec{font:600 14px 'IBM Plex Sans';letter-spacing:.14em;color:#B4332A}" +
		".ovs .web h1{font:700 58px/1.08 'IBM Plex Sans';letter-spacing:-.015em;margin-top:10px}" +
		".ovs .web .by{font:400 19px 'IBM Plex Sans';color:#6B7079;margin-top:14px}" +
		".ovs .web p{font:400 32px/1.5 'IBM Plex Sans';color:#2A2D33;margin-top:20px}" +
		'.ovs .web .ph{display:block;height:18px;background:#ECEEF1;border-radius:4px;margin-top:16px}'

	// Where the speaker sits by default: pushed left for an inset clip, right beside an article card (and a quote card
	// where the theme draws it as a card over the footage).
	function defaultFraming(s, th) {
		if (s.type === 'clip') return s.layout === 'inset' ? 100 : 50
		if (s.type === 'source') return s.kind === 'quote' ? (th.defaults?.quote ?? 50) : 0
		return 50
	}

	function create(o) {
		var cfg = o.config || {},
			name = o.style || cfg.style,
			th = themes[name]
		if (!th)
			throw new Error(
				`overlay style "${name}" is not registered; load its overlay_style_*.js after overlay_styles.js`
			)
		var problems = validate(cfg)
		if (problems.length) throw new Error(`overlay timeline refused:\n  ${problems.join('\n  ')}`)
		var W = o.W,
			H = o.H,
			fps = cfg.fps || 30,
			punch = cfg.punch || 1.5,
			rms = cfg.rms || [],
			rmsFps = cfg.rmsFps || fps,
			segs = (cfg.segments || []).map((x) => resolve(x, cfg)).sort((a, b) => a.start - b.start),
			fade = cfg.fade || {},
			foot = cfg.footage || {}

		if (!document.getElementById('ovs-css')) {
			const st = document.createElement('style')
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

		// Natural size of each article screenshot, so a box in image pixels lands in the right place at any display size.
		var sizes = {}
		var ready = Promise.all(
			segs
				.filter((x) => x.type === 'source' && x.image)
				.map(
					(x) =>
						new Promise((res) => {
							var im = new Image()
							im.onload = () => {
								sizes[x.image] = [im.naturalWidth, im.naturalHeight]
								res()
							}
							im.onerror = () => res()
							im.src = x.image
						})
				)
		)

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
		E.esc = esc
		E.licence = (seg) => esc(seg.licenceLabel || licenceLabel(seg.licence))
		E.land = LAND
		// Highlight i starts 600 ms after the card lands and takes 400 ms; the next follows 300 ms after it ends.
		E.sweep = (u, i) => eio((u - (LAND + 0.6 + i * 0.7)) / 0.4)
		// The picture of a clip at u seconds into its segment: a frame sequence, a still, or a drawn placeholder.
		E.clipPicture = (seg, u) => {
			var f = seg.frames
			if (f?.frames) {
				const n = f.count || Infinity,
					i = Math.min(n, Math.max(1, Math.round(u * (f.fps || fps)) + 1 + (f.offset || 0)))
				const src = f.frames.replace(/%0(\d)d/, (_, w) => String(i).padStart(+w, '0'))
				return `<img src="${esc(src)}" style="width:100%;height:100%;object-fit:cover;display:block">`
			}
			if (seg.image)
				return `<img src="${esc(seg.image)}" style="width:100%;height:100%;object-fit:cover;display:block">`
			return placeholderClip(u, seg.layout)
		}
		// Text with its highlight phrases marked. The theme paints the mark (th.hl); the phrase never breaks across lines.
		E.markText = (text, seg, u) => {
			var hit = []
			seg.highlights.forEach((h, i) => {
				var at = typeof h === 'string' ? String(text).indexOf(h) : -1
				if (at >= 0) hit.push({ i: i, at: at, h: h })
			})
			hit.sort((a, b) => a.at - b.at)
			var out = '',
				pos = 0
			hit.forEach((x) => {
				if (x.at < pos) return
				var p = E.sweep(u, x.i),
					padx = th.hl.padx,
					inner = esc(x.h)
				out += esc(String(text).slice(pos, x.at))
				out += `<span style="${th.hl.italic ? 'font-style:italic;' : ''}position:relative;display:inline-block;white-space:nowrap;isolation:isolate;padding:0 ${padx}px${p >= 1 ? `;color:${th.hl.ink}` : ''}"><i style="position:absolute;z-index:-1;left:0;top:${th.hl.top}px;bottom:${th.hl.top}px;width:${p * 100}%;${p > 0.001 ? th.hl.paint(p) : 'display:none'}"></i>${inner}${p > 0.001 && p < 1 ? `<span aria-hidden="true" style="position:absolute;left:${padx}px;top:0;color:${th.hl.ink};font-style:inherit;clip-path:inset(0 ${(1 - p) * 100}% 0 0)">${inner}</span>` : ''}</span>`
				pos = x.at + String(x.h).length
			})
			return out + esc(String(text).slice(pos))
		}
		// The content of an article card, filling its frame: the screenshot as published with a mark on top of each box,
		// or, with no screenshot, a neutral page. Boxes are [x, y, w, h] in image pixels.
		E.article = (seg, u) => {
			if (!seg.image) return placeholderPage(seg, (p) => E.markText(p, seg, u))
			var sz = sizes[seg.image] || [1, 1]
			var boxes = seg.highlights
				.map((h, i) => {
					if (typeof h === 'string') return ''
					var p = E.sweep(u, i)
					if (p <= 0.001) return ''
					return `<i style="position:absolute;mix-blend-mode:multiply;left:${(h[0] / sz[0]) * 100}%;top:${(h[1] / sz[1]) * 100}%;width:${((h[2] * p) / sz[0]) * 100}%;height:${(h[3] / sz[1]) * 100}%;${th.hl.paint(p)}"></i>`
				})
				.join('')
			return `<div style="position:relative;width:100%;overflow:hidden"><img src="${esc(seg.image)}" style="width:100%;display:block">${boxes}</div>`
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
			audioPlan: audioPlan(cfg),
			draw: (t) => ready.then(() => drawAt(t)),
		}
		function drawAt(t) {
			var x = 50,
				html = '',
				chapter = 0
			segs.forEach((s) => {
				var fr = s.framing === undefined ? defaultFraming(s, th) : s.framing
				x += (fr - 50) * (eio((t - (s.start - 0.25)) / 0.5) - eio((t - (s.end - 0.1)) / 0.5))
				if (t >= s.start && t < s.end + 0.001) {
					const u = t - s.start,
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
			// Wait for the footage frame and for every picture in the overlay (clip frames, screenshots).
			var waits = [].slice.call(ov.querySelectorAll('img')).map((im) => im.decode().catch(() => {}))
			var src = framePath(t)
			if (src && bg.getAttribute('src') !== src) {
				bg.setAttribute('src', src)
				waits.push(bg.decode().catch(() => {}))
			}
			return Promise.all(waits)
		}
	}

	window.OverlayStyles = {
		create: create,
		theme: theme,
		lint: lint,
		validate: validate,
		audioPlan: audioPlan,
		sourceHold: (seg) => sourceHold(resolve(seg, {})),
		licenceLabel: licenceLabel,
		GLASS_MIN: GLASS_MIN,
		helpers: { clamp: clamp, eo: eo, eio: eio, back: back, env: env },
	}
})()
