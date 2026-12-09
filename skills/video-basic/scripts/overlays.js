/* Motion-graphics overlays for real footage: lower third, callout, animated title, chapter progress bar.
 *
 * Load it next to the page (render.py copies it beside any page that links it), then:
 *
 *   <script src="overlays.js"></script>
 *   const OV = Overlays.create({ host, W, H, brand: BRAND, items: BEATS.overlays, chapters: [...], map });
 *   function render(t){ ...footage...; OV.draw(t); }
 *
 * Everything is a pure function of t (seconds), so frame-by-frame capture stays deterministic: no CSS
 * transitions, timers or Date.now(). Vertical (H > W) uses the 1080x1920 layout and keeps clear of the
 * Shorts/Reels/TikTok UI zones (top 220, bottom 420, button rail), the same zones check.py enforces.
 *
 * Items (the `overlays` array in beats.json; times are seconds from the start of the video):
 *   { "type": "lower-third", "start": 1, "end": 5, "name": "Maya Okafor", "role": "Staff engineer", "tag": "VIDEO-AI" }
 *   { "type": "callout", "start": 6, "end": 10, "label": "Approve it from your phone",
 *     "target": { "x": 0.345, "y": 0.47, "r": 118 } }       // x, y in footage coordinates 0..1
 *   { "type": "title", "start": 0, "end": 4, "title": "Ship it in two commands.", "kicker": "Chapter 01 · Intro" }
 *   { "type": "progress" }                                   // opt-in; spans the whole video
 * Colours: brand.colors.accent for bars and chips (default #818cf8), brand.colors.pill for the callout
 * (default #ffd43b), or a per-item "accent" / "color" override.
 */
;(() => {
	var clamp = (x, a, b) => {
		a = a === undefined ? 0 : a
		b = b === undefined ? 1 : b
		return Math.min(b, Math.max(a, x))
	}
	var P = (t, s, d) => clamp((t - s) / d)
	var eo = (x) => 1 - (1 - x) ** 3
	var eio = (x) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2)
	var spr = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : 1 - Math.exp(-6 * x) * Math.cos(8.5 * x))
	var lerp = (a, b, x) => a + (b - a) * x
	var NS = 'http://www.w3.org/2000/svg'

	var CSS =
		'.ov-root{position:absolute;inset:0;z-index:50;pointer-events:none;font-family:"Inter Tight","Inter",system-ui,sans-serif}' +
		'.ov-root *{box-sizing:border-box;margin:0;padding:0}' +
		'.ov-lt{position:absolute;display:none;align-items:stretch}' +
		'.ov-lt .bar{width:10px;background:var(--ov-acc);transform-origin:50% 100%}' +
		'.ov-lt .txt{display:flex;flex-direction:column;align-items:flex-start}' +
		'.ov-lt .name{background:#fff;color:var(--ov-ink);font-weight:800;letter-spacing:-.03em;line-height:1;white-space:nowrap;box-shadow:0 10px 28px rgba(10,14,22,.22)}' +
		'.ov-lt .role{background:var(--ov-plate);color:#fff;font-weight:600;letter-spacing:-.005em;line-height:1;white-space:nowrap;display:flex;gap:.6em;align-items:baseline}' +
		'.ov-lt .role b{font-family:"JetBrains Mono",monospace;font-weight:600;color:var(--ov-acc);font-size:.78em;letter-spacing:.06em}' +
		'.ov-dim{position:absolute;inset:0;background:var(--ov-ink);display:none;opacity:0}' +
		'.ov-ti{position:absolute;left:0;right:0;text-align:center;display:none}' +
		'.ov-ti .kick{display:inline-block;font-family:"JetBrains Mono",monospace;font-weight:700;letter-spacing:.22em;text-transform:uppercase;color:var(--ov-ink);background:var(--ov-acc);padding:.45em .55em .4em .75em;border-radius:8px}' +
		'.ov-ti .head{color:#fff;font-weight:900;letter-spacing:-.045em;line-height:.98}' +
		'.ov-ti .head span{display:inline-block;margin:0 .12em}' +
		'.ov-ti .rule{height:10px;background:var(--ov-acc);margin:0 auto;transform-origin:0 50%}' +
		'.ov-co{position:absolute;inset:0;overflow:visible;display:none}' +
		'.ov-colabel{position:absolute;display:none;background:var(--ov-pill);color:var(--ov-pilltext);font-weight:850;letter-spacing:-.025em;line-height:1;white-space:nowrap;border-radius:14px}' +
		'.ov-pb{position:absolute;display:none;gap:8px}' +
		'.ov-pb .seg{flex:1;height:100%;background:rgba(255,255,255,.32);border-radius:99px;overflow:hidden;box-shadow:0 2px 10px rgba(0,0,0,.35)}' +
		'.ov-pb .seg i{display:block;height:100%;background:var(--ov-acc);border-radius:99px}' +
		'.ov-chip{position:absolute;display:none;background:var(--ov-plate);color:#fff;border-radius:12px;font-weight:600;white-space:nowrap;gap:.55em;align-items:baseline;line-height:1}' +
		'.ov-chip b{font-family:"JetBrains Mono",monospace;color:var(--ov-acc);font-weight:600;font-size:.8em;letter-spacing:.06em}'

	function el(tag, cls, parent, html) {
		var e = document.createElement(tag)
		if (cls) e.className = cls
		if (html !== undefined) e.innerHTML = html
		if (parent) parent.appendChild(e)
		return e
	}
	function esc(s) {
		return String(s).replace(
			/[&<>"]/g,
			(m) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[m]
		)
	}

	// Maps footage coordinates (0..1) to stage pixels for a cover-cropped image or video with an optional
	// slow zoom: pass the same focus (fx, fy) and zoom the page uses to draw the footage, and a callout
	// tracks it through a Ken Burns move and the 9:16 crop.
	function cover(o) {
		var k = o.zoom || 1
		var sc = Math.max(o.W / o.iw, o.H / o.ih) * k,
			dw = o.iw * sc,
			dh = o.ih * sc
		var fx = o.fx === undefined ? 0.5 : o.fx,
			fy = o.fy === undefined ? 0.5 : o.fy
		var ox = clamp(fx * dw - o.W / 2, 0, Math.max(0, dw - o.W)),
			oy = clamp(fy * dh - o.H / 2, 0, Math.max(0, dh - o.H))
		return (x, y) => [x * dw - ox, y * dh - oy]
	}

	function lowerThird(root, it, V) {
		var node = el(
			'div',
			'ov-lt',
			root,
			'<div class="bar"></div><div class="txt"><div class="name"></div><div class="role"><b></b><span></span></div></div>'
		)
		var bar = node.querySelector('.bar'),
			name = node.querySelector('.name'),
			role = node.querySelector('.role')
		name.textContent = it.name || ''
		role.querySelector('b').textContent = it.tag || ''
		role.querySelector('b').style.display = it.tag ? '' : 'none'
		role.querySelector('span').textContent = it.role || ''
		var nm = V ? 58 : 62,
			rl = V ? 28 : 30
		name.style.fontSize = `${nm}px`
		name.style.padding = `${nm * 0.28}px ${nm * 0.5}px ${nm * 0.24}px`
		role.style.fontSize = `${rl}px`
		role.style.padding = `${rl * 0.5}px ${nm * 0.5}px`
		if (it.accent) node.style.setProperty('--ov-acc', it.accent)
		if (V) {
			node.style.left = '64px'
			node.style.bottom = '450px'
		} // bottom edge at y 1470, above the 420px platform zone
		else {
			node.style.left = '96px'
			node.style.bottom = '132px'
		}
		return (t) => {
			var d = it.end - it.start,
				u = t - it.start,
				a = 0.35,
				o = d - 0.55
			var on = u >= a && u <= d
			node.style.display = on ? 'flex' : 'none'
			if (!on) return
			var out = eio(P(u, o, 0.4))
			bar.style.transform = `scaleY(${spr(P(u, a, 0.55)) * (1 - P(u, o + 0.25, 0.2))})`
			var n = eo(P(u, a + 0.12, 0.45)),
				r = eo(P(u, a + 0.3, 0.45))
			name.style.clipPath = `inset(0 ${(1 - n) * 100}% 0 ${out * 100}%)`
			role.style.clipPath = `inset(0 ${(1 - r) * 100}% 0 ${eio(P(u, o - 0.08, 0.4)) * 100}%)`
			role.style.transform = `translateY(${(1 - r) * 14}px)`
		}
	}

	function title(root, it, V, _W, H) {
		var dim = el('div', 'ov-dim', root)
		var node = el('div', 'ov-ti', root)
		var words = String(it.title || it.text || '')
			.split(/\s+/)
			.filter(Boolean)
		node.innerHTML = `<div class="kick"></div><div class="head">${words.map((w) => `<span>${esc(w)}</span>`).join(' ')}</div><div class="rule"></div>`
		var kick = node.querySelector('.kick'),
			head = node.querySelector('.head'),
			rule = node.querySelector('.rule')
		var spans = [].slice.call(head.children)
		kick.textContent = it.kicker || ''
		kick.style.display = it.kicker ? 'inline-block' : 'none'
		if (it.accent) {
			node.style.setProperty('--ov-acc', it.accent)
		}
		head.style.fontSize = `${V ? 118 : 136}px`
		kick.style.fontSize = `${V ? 24 : 26}px`
		kick.style.marginBottom = `${V ? 26 : 30}px`
		rule.style.width = `${V ? 220 : 280}px`
		rule.style.marginTop = `${V ? 34 : 40}px`
		if (V) {
			head.style.padding = '0 64px'
			node.style.top = '560px'
		} else {
			node.style.display = 'block'
			node.style.visibility = 'hidden'
			node.style.top = `${Math.round((H - node.offsetHeight) / 2 - 10)}px`
			node.style.visibility = ''
			node.style.display = 'none'
		}
		return (t) => {
			var d = it.end - it.start,
				u = t - it.start,
				a = 0.3,
				o = d - 0.5
			var on = u >= a - 0.01 && u <= d
			node.style.display = dim.style.display = on ? 'block' : 'none'
			if (!on) return
			var vin = eo(P(u, a, 0.5)),
				vout = 1 - eio(P(u, o, 0.45))
			dim.style.opacity = 0.42 * Math.min(vin, vout)
			var k = eo(P(u, a, 0.45))
			kick.style.opacity = k
			kick.style.transform = `translateY(${(1 - k) * 16}px)`
			spans.forEach((w, i) => {
				var s = a + 0.18 + i * 0.09,
					x = P(u, s, 0.7)
				w.style.opacity = eo(P(u, s, 0.35))
				w.style.transform = `translateY(${(1 - spr(x)) * 46}px)`
				var b = (1 - eo(P(u, s, 0.45))) * 14
				w.style.filter = b > 0.05 ? `blur(${b}px)` : 'none'
			})
			rule.style.clipPath = `inset(0 ${(1 - eio(P(u, a + 0.18 + spans.length * 0.09 + 0.15, 0.5))) * 100}% 0 0)`  // not a scaleX: a scaled layer is re-rastered a frame late, so the first paint differs
			var bo = (1 - vout) * 22
			node.style.opacity = vout
			node.style.filter = bo > 0.05 ? `blur(${bo}px)` : 'none'
		}
	}

	function callout(root, it, V, W, H, getMap, pillColor) {
		var svg = document.createElementNS(NS, 'svg')
		svg.setAttribute('class', 'ov-co')
		svg.setAttribute('width', W)
		svg.setAttribute('height', H)
		root.appendChild(svg)
		var mk = (tag, attrs) => {
			var e = document.createElementNS(NS, tag)
			for (var k in attrs) e.setAttribute(k, attrs[k])
			svg.appendChild(e)
			return e
		}
		var col = it.color || pillColor,
			halo = 'rgba(10,14,22,.55)'
		var pulse = mk('circle', { fill: 'none', stroke: col, 'stroke-width': 4 })
		var ringS = mk('circle', {
			fill: 'none',
			stroke: halo,
			'stroke-width': 15,
			'stroke-linecap': 'round',
		})
		var ring = mk('circle', {
			fill: 'none',
			stroke: col,
			'stroke-width': 7,
			'stroke-linecap': 'round',
		})
		var arrS = mk('path', {
			fill: 'none',
			stroke: halo,
			'stroke-width': 15,
			'stroke-linecap': 'round',
		})
		var arr = mk('path', {
			fill: 'none',
			stroke: col,
			'stroke-width': 7,
			'stroke-linecap': 'round',
		})
		var headS = mk('path', {
			fill: 'none',
			stroke: halo,
			'stroke-width': 15,
			'stroke-linecap': 'round',
			'stroke-linejoin': 'round',
		})
		var head = mk('path', {
			fill: 'none',
			stroke: col,
			'stroke-width': 7,
			'stroke-linecap': 'round',
			'stroke-linejoin': 'round',
		})
		var label = el('div', 'ov-colabel', root)
		label.textContent = it.label || ''
		if (it.color) label.style.setProperty('--ov-pill', it.color)
		var fs = V ? 42 : 44
		label.style.fontSize = `${fs}px`
		label.style.padding = `${fs * 0.34}px ${fs * 0.45}px ${fs * 0.3}px`
		var tg = it.target || { x: 0.5, y: 0.5 }
		var r = tg.r || (V ? 120 : 118)
		var lo = V ? 230 : 96,
			hi = V ? 1500 : H - 96 // label stays inside the platform-safe band on 9:16
		return (t) => {
			var d = it.end - it.start,
				u = t - it.start,
				a = 0.35,
				o = d - 0.5
			var on = u >= a && u <= d
			svg.style.display = label.style.display = on ? 'block' : 'none'
			if (!on) return
			var pt = getMap(t)(tg.x, tg.y),
				cx = pt[0],
				cy = pt[1]
			var lw = label.offsetWidth,
				lh = label.offsetHeight
			var lx = V ? 64 : clamp(cx + 300, 96, W - 96 - lw)
			var ly = clamp(V ? cy + r + 230 : cy - r - 190, lo, hi - lh)
			label.style.left = `${lx}px`
			label.style.top = `${ly}px`
			var below = ly > cy // label under the target: the arrow leaves its top edge
			var sx = V ? lx + lw * 0.42 : lx + 60,
				sy = below ? ly - 14 : ly + lh + 14
			var ang = Math.atan2(sy - cy, sx - cx),
				ex = cx + Math.cos(ang) * (r + 20),
				ey = cy + Math.sin(ang) * (r + 20)
			var qx = V ? sx - 40 : ex + 40,
				qy = below ? ey + 60 : sy + 40
			var dpath = `M${sx},${sy} Q${qx},${qy} ${ex},${ey}`
			arr.setAttribute('d', dpath)
			arrS.setAttribute('d', dpath)
			var L = arr.getTotalLength()
			var vout = 1 - eio(P(u, o, 0.4))
			;[ring, ringS].forEach((c) => {
				c.setAttribute('cx', cx)
				c.setAttribute('cy', cy)
				c.setAttribute('r', r)
				var C = 2 * Math.PI * r
				c.setAttribute('stroke-dasharray', C)
				c.setAttribute('stroke-dashoffset', C * (1 - eio(P(u, a, 0.6))))
				c.setAttribute('transform', `rotate(-110 ${cx} ${cy})`)
			})
			var ap = eo(P(u, a + 0.45, 0.4))
			;[arr, arrS].forEach((p) => {
				p.setAttribute('stroke-dasharray', L)
				p.setAttribute('stroke-dashoffset', L * (1 - ap))
			})
			var p1 = arr.getPointAtLength(L),
				p0 = arr.getPointAtLength(Math.max(0, L - 8))
			var th = Math.atan2(p1.y - p0.y, p1.x - p0.x),
				hs = 26 * spr(P(u, a + 0.8, 0.5)),
				h1 = th + Math.PI - 0.5,
				h2 = th + Math.PI + 0.5
			var hd = `M${p1.x + Math.cos(h1) * hs},${p1.y + Math.sin(h1) * hs} L${p1.x},${p1.y} L${p1.x + Math.cos(h2) * hs},${p1.y + Math.sin(h2) * hs}`
			head.setAttribute('d', hd)
			headS.setAttribute('d', hd)
			head.style.opacity = headS.style.opacity = hs > 1 ? 1 : 0
			var lp = eo(P(u, a + 0.7, 0.4)),
				ls = spr(P(u, a + 0.7, 0.6))
			label.style.clipPath = `inset(0 ${(1 - lp) * 100}% 0 0 round 14px)`
			label.style.transform = `rotate(-1.5deg) scale(${lerp(0.9, 1, ls)})`
			label.style.opacity = lp > 0 ? vout : 0
			var pu = u - (a + 0.9)
			if (pu > 0) {
				const ph = (pu % 1.6) / 1.6
				pulse.setAttribute('cx', cx)
				pulse.setAttribute('cy', cy)
				pulse.setAttribute('r', r * lerp(1, 1.35, eo(ph)))
				pulse.style.opacity = 0.7 * (1 - ph)
			} else pulse.style.opacity = 0
			svg.style.opacity = vout
			var b = (1 - vout) * 14
			svg.style.filter = label.style.filter = b > 0.05 ? `blur(${b}px)` : 'none'
		}
	}

	function progress(root, it, V, chapters, total) {
		var track = el('div', 'ov-pb', root)
		var segs = chapters.map(() => el('i', '', el('div', 'seg', track)))
		var chip = el('div', 'ov-chip', root, '<b></b><span></span>')
		var num = chip.querySelector('b'),
			txt = chip.querySelector('span')
		if (it.accent) {
			track.style.setProperty('--ov-acc', it.accent)
			chip.style.setProperty('--ov-acc', it.accent)
		}
		if (V) {
			// top bar under the platform's top 220px; chip below it
			track.style.left = track.style.right = '64px'
			track.style.top = '236px'
			track.style.height = '8px'
			chip.style.left = '64px'
			chip.style.top = '262px'
			chip.style.fontSize = '28px'
			chip.style.padding = '14px 20px'
		} else {
			track.style.left = track.style.right = '96px'
			track.style.bottom = '52px'
			track.style.height = '10px'
			chip.style.right = '96px'
			chip.style.bottom = '82px'
			chip.style.fontSize = '30px'
			chip.style.padding = '14px 22px'
		}
		return (t) => {
			var n = chapters.length,
				si = 0
			for (let i = 0; i < n; i++) {
				if (t >= chapters[i].start) si = i
			}
			track.style.display = 'flex'
			chapters.forEach((c, i) => {
				segs[i].style.width = `${clamp((t - c.start) / Math.max(0.001, c.end - c.start)) * 100}%`
			})
			track.style.opacity = eo(P(t, 0.15, 0.5))
			var c = chapters[si],
				u = t - c.start,
				hold = Math.min(2.9, Math.max(0.6, c.end - c.start - 0.35))
			var inn = eo(P(u, 0.25, 0.4)),
				v = inn * (1 - eio(P(u, hold, 0.35)))
			if (u < 0) v = 0
			num.textContent = `${String(si + 1).padStart(2, '0')}/${String(n).padStart(2, '0')}`
			txt.textContent = c.label
			chip.style.display = v > 0.001 ? 'flex' : 'none'
			chip.style.opacity = v
			chip.style.transform = `translateY(${(1 - inn) * 14}px)`
			void total
		}
	}

	// opts: host (the stage element to draw into), W, H, items (the overlays array), brand (brand.json),
	//       chapters ([{start,end,label}], for the progress bar), map (t => (x,y) => [px,py], for callouts)
	function create(opts) {
		var W = opts.W,
			H = opts.H,
			V = H > W
		var colors = opts.brand?.colors || {}
		if (!document.getElementById('ov-css')) {
			const s = el('style', '', document.head)
			s.id = 'ov-css'
			s.textContent = CSS
		}
		var root = el('div', 'ov-root', opts.host || document.body)
		root.style.setProperty('--ov-acc', colors.accent || '#818cf8')
		root.style.setProperty('--ov-pill', colors.pill || '#ffd43b')
		root.style.setProperty('--ov-pilltext', colors.pillText || '#141420')
		root.style.setProperty('--ov-ink', '#0a0e16')
		root.style.setProperty('--ov-plate', 'rgba(10,14,22,.86)')
		var map = opts.map || (() => (x, y) => [x * W, y * H])
		var chapters = (opts.chapters || []).slice()
		var total = chapters.length ? chapters[chapters.length - 1].end : 0
		var draws = []
		;(opts.items || []).forEach((it) => {
			if (it.type === 'lower-third') draws.push(lowerThird(root, it, V))
			else if (it.type === 'title') draws.push(title(root, it, V, W, H))
			else if (it.type === 'callout')
				draws.push(callout(root, it, V, W, H, map, colors.pill || '#ffd43b'))
			else if (it.type === 'progress' && chapters.length)
				draws.push(progress(root, it, V, it.chapters || chapters, total))
		})
		return {
			draw: (t) => {
				draws.forEach((f) => {
					f(t)
				})
			},
		}
	}

	window.Overlays = { create: create, cover: cover }
})()
