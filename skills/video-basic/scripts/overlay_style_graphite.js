/* Overlay style A, Graphite: dark glass cards, violet accent, serif words. Registers "graphite" with overlay_styles.js.
 *
 * Colour: glass rgba(18,19,23,.84) + 26px backdrop blur, 1px rgba(255,255,255,.12) border; text #F4F4F6, labels #A9AAB6,
 * accent violet #A898FF with a soft glow. Fonts: Instrument Serif (words, titles), Space Grotesk (labels), JetBrains Mono
 * (numbers); CJK falls back to Noto Serif SC. Shape: 18px radius, violet corner brackets 9px outside each card, screen
 * tilted rotateY(-16deg) rotateX(5deg) with a violet edge glow, dotted connector with travelling dots.
 *
 * Do not lower GLASS.a below 0.84: on a white wall the violet accent is 4.73:1 and labels 5.01:1 at .84, only 3.3:1 at .74.
 * overlay_styles.js refuses to register a theme below that, and tests/test_overlay_styles.py checks this file.
 */
;(() => {
	var GLASS = { r: 18, g: 19, b: 23, a: 0.84 }
	var H = OverlayStyles.helpers,
		eo = H.eo,
		eio = H.eio,
		back = H.back,
		clamp = H.clamp,
		env = H.env
	var SERIF = "'Instrument Serif','Noto Serif SC',serif"
	var GL = `rgba(${GLASS.r},${GLASS.g},${GLASS.b},${GLASS.a})`
	var brk = '<div class="brk"><i></i><i></i><i></i><i></i></div>'

	var css =
		`.ovs-graphite{--glass:${GL};--line:rgba(255,255,255,.12);--ink:#F4F4F6;--mute:#A9AAB6;--acc:#A898FF;--accGlow:rgba(168,152,255,.35)}` +
		'.ovs-graphite .glass{background:var(--glass);backdrop-filter:blur(26px) saturate(115%);-webkit-backdrop-filter:blur(26px) saturate(115%);border:1px solid var(--line);border-radius:18px;color:var(--ink)}' +
		'.ovs-graphite .brk{position:absolute;inset:-9px;pointer-events:none}' +
		'.ovs-graphite .brk i{position:absolute;width:26px;height:26px;border-color:var(--acc);border-style:solid;border-width:0}' +
		'.ovs-graphite .brk i:nth-child(1){left:0;top:0;border-left-width:2px;border-top-width:2px}' +
		'.ovs-graphite .brk i:nth-child(2){right:0;top:0;border-right-width:2px;border-top-width:2px}' +
		'.ovs-graphite .brk i:nth-child(3){left:0;bottom:0;border-left-width:2px;border-bottom-width:2px}' +
		'.ovs-graphite .brk i:nth-child(4){right:0;bottom:0;border-right-width:2px;border-bottom-width:2px}' +
		".ovs-graphite .label{font:500 18px 'Space Grotesk','Noto Serif SC',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--mute)}" +
		".ovs-graphite .mono{font:500 18px 'JetBrains Mono',monospace;color:var(--acc);letter-spacing:.04em}"

	var ICON = {
		plan: (c) =>
			`<svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="1.7" stroke-linecap="round"><circle cx="5" cy="6" r="1.2"/><circle cx="5" cy="12" r="1.2"/><circle cx="5" cy="18" r="1.2"/><path d="M9.5 6H20M9.5 12H20M9.5 18H16"/></svg>`,
		doc: (c) =>
			`<svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h4"/></svg>`,
		home: (c) =>
			`<svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="M3.5 11 12 4l8.5 7"/><path d="M6 9.5V20h12V9.5M10 20v-5h4v5"/></svg>`,
		mic: (c, s) =>
			`<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/></svg>`,
	}
	var PATH = 'M200 380 C 330 300, 380 300, 500 380 S 670 460, 800 380'
	var pathEl = document.createElementNS('http://www.w3.org/2000/svg', 'path')
	pathEl.setAttribute('d', PATH)
	var PLEN = pathEl.getTotalLength()

	function esc(s) {
		return String(s === undefined ? '' : s).replace(
			/[&<>"]/g,
			(m) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[m]
		)
	}

	var components = {
		lower: (c) => {
			var u = c.u,
				d = c.d,
				E = c.E,
				s = c.seg
			return `<div class="abs glass" style="left:110px;top:792px;padding:26px 40px 26px 32px;display:flex;align-items:center;gap:28px;${E.cardStyle(u, d)}">${brk}
 <div style="width:6px;align-self:stretch;border-radius:3px;background:var(--acc);box-shadow:0 0 18px var(--accGlow);transform:scaleY(${eo((u - 0.1) / 0.4)});transform-origin:50% 100%"></div>
 <div><div style="font:400 60px/1 ${SERIF};${E.blurIn(u, 0.15)}">${esc(s.name)}</div>
 <div class="label" style="margin-top:12px;color:#C9C9D3;${E.blurIn(u, 0.32)}">${esc(s.role)}</div></div>
 ${s.tag ? `<div class="mono" style="margin-left:26px;align-self:flex-start;font-size:15px;${E.blurIn(u, 0.5)}">${esc(s.tag)}</div>` : ''}</div>`
		},

		caption: (c) => {
			var u = c.u,
				d = c.d,
				t = c.t,
				f = c.f,
				E = c.E,
				s = c.seg,
				W = s.words || []
			var cur = -1
			W.forEach((w, i) => {
				if (t >= w.at) cur = i
			})
			// Each word appears on its transcript timestamp. Upcoming words stay dim; the current word takes the accent
			// colour, a glow, a small lift and an underline (so it does not rely on colour alone); a key word stays italic violet.
			var words = W.map((w, i) => {
				var col,
					sh = '',
					lift = 0,
					ul = ''
				if (i < cur) col = 'var(--ink)'
				else if (i === cur) {
					col = 'var(--acc)'
					sh = 'text-shadow:0 0 28px var(--accGlow);'
					lift = (1 - eo((t - w.at) / 0.18)) * 6
					ul = 'text-decoration:underline;text-decoration-thickness:3px;text-underline-offset:10px;'
				} else col = 'rgba(255,255,255,.18)'
				if (i < cur && w.key) {
					col = 'var(--acc)'
					sh = 'text-shadow:0 0 28px var(--accGlow);'
				}
				return `<span style="display:inline-block;color:${col};${sh}${ul}${w.key ? 'font-style:italic;' : ''}transform:translateY(${-lift}px)">${esc(w.w)}</span>`
			}).join(' ')
			// Waveform: the played part follows the real audio level of the frames just before this one.
			var bars = '',
				n = 54
			for (let i = 0; i < n; i++) {
				const fr = f - (n - 1 - i),
					shape = Math.sin((Math.PI * (i + 0.5)) / n) ** 0.35,
					h = Math.max(4, Math.round(64 * shape * E.level(fr))),
					op = fr < 0 ? 0.15 : 0.35 + 0.65 * (i / n)
				bars += `<i style="display:block;width:5px;height:${h}px;border-radius:3px;background:#A898FF;opacity:${op};${i > n - 8 ? 'box-shadow:0 0 10px rgba(168,152,255,.55)' : ''}"></i>`
			}
			var L = E.level(f)
			return `<div class="abs glass" style="left:110px;top:330px;width:820px;padding:44px 52px 40px;${E.cardStyle(u, d)}">${brk}
 <div class="label" style="margin-bottom:22px;${E.blurIn(u, 0.1)}">${esc(s.label || 'Live caption')}</div>
 <div style="font:400 92px/1.02 ${SERIF};letter-spacing:-.01em;${E.blurIn(u, 0.15)}">${words}</div>
 <div style="display:flex;align-items:center;gap:20px;margin-top:34px;${E.blurIn(u, 0.25)}">
  <div style="width:58px;height:58px;border-radius:50%;border:1.5px solid var(--acc);display:grid;place-items:center;box-shadow:0 0 ${10 + 26 * L}px rgba(168,152,255,${0.2 + 0.4 * L})">${ICON.mic('#F4F4F6', 26)}</div>
  <div style="display:flex;align-items:center;gap:6px;height:64px">${bars}</div>
 </div></div>`
		},

		inset: (c) => {
			var u = c.u,
				d = c.d,
				E = c.E,
				s = c.seg
			var v = env(u, d, 0.55, 0.25),
				ry = -16 - (1 - v.e) * 22,
				tx = (1 - v.e) * 90
			var screen = s.image
				? `<img src="${esc(s.image)}" style="width:100%;height:100%;object-fit:cover;display:block">`
				: E.placeholderScreen(u, s.url)
			var b = env(u - 1.4, d - 1.4, 0.4, 0.2),
				pop = back((u - 1.4) / 0.45),
				bd = s.badge
			var badge = bd
				? `<div class="abs glass" style="left:1560px;top:700px;padding:18px 24px;display:flex;align-items:center;gap:14px;opacity:${u < 1.4 ? 0 : b.v};transform:scale(${u < 1.4 ? 0.9 : 0.9 + 0.1 * pop});transform-origin:0 100%">${brk}
 <span class="mono" style="font-size:40px;font-weight:600">${esc(bd.value)}</span><span class="label" style="font-size:15px">${esc(bd.label)}</span></div>`
				: ''
			var tag = s.url || s.label
			return `<div class="abs" style="left:880px;top:170px;width:900px;height:600px;perspective:1800px;opacity:${v.v}">
 <div style="width:100%;height:100%;transform:translateX(${tx}px) rotateY(${ry}deg) rotateX(5deg);transform-origin:left center;border-radius:16px;padding:10px;background:var(--glass);border:1.5px solid var(--acc);box-shadow:0 0 0 1px rgba(168,152,255,.25),0 0 ${30 + 30 * v.e}px rgba(168,152,255,.45),0 40px 80px rgba(0,0,0,.45)">
  <div style="width:100%;height:100%;border-radius:9px;overflow:hidden">${screen}</div></div></div>
 ${badge}
 ${tag ? `<div class="abs mono" style="left:900px;top:820px;color:#F4F4F6;font-size:16px;background:var(--glass);padding:8px 14px;border-radius:8px;${E.blurIn(u, 0.6)};opacity:${eo((u - 0.6) / 0.35) * (1 - clamp((u - (d - 0.2)) / 0.2))}">SCREEN · ${esc(tag)}</div>` : ''}`
		},

		diagram: (c) => {
			var u = c.u,
				d = c.d,
				E = c.E,
				s = c.seg
			var conn = eo((u - 1.2) / 1.0),
				dots = ''
			if (u > 2.0) {
				for (let k = 0; k < 2; k++) {
					const p = ((u - 2.0) * 0.38 + k * 0.5) % 1,
						pt = pathEl.getPointAtLength(p * PLEN),
						a = Math.sin(Math.PI * p)
					dots += `<circle cx="${pt.x}" cy="${pt.y}" r="5" fill="#A898FF" opacity="${a}" style="filter:drop-shadow(0 0 8px #A898FF)"/>`
				}
			}
			var nodes = (s.nodes || [])
				.slice(0, 3)
				.map((n, i) => {
					var t0 = 0.55 + i * 0.28,
						p = eo((u - t0) / 0.4),
						sw = eo((u - t0 - 0.25) / 0.7)
					return `<div class="abs" style="left:${200 + 300 * i - 75}px;top:305px;width:150px;text-align:center;opacity:${p};transform:scale(${0.86 + 0.14 * p})">
   <div style="position:relative;width:150px;height:150px;border-radius:50%;border:1.5px solid rgba(255,255,255,.28);display:grid;place-items:center;background:rgba(30,31,38,.94)">
    <svg class="abs" style="inset:-12px" width="174" height="174"><circle cx="87" cy="87" r="84" fill="none" stroke="#A898FF" stroke-width="2" stroke-dasharray="${(90 + i * 60) * sw} 600" stroke-linecap="round" transform="rotate(-90 87 87)" style="filter:drop-shadow(0 0 6px #A898FF)"/></svg>
    ${(ICON[n.icon] || ICON.doc)('#F4F4F6')}</div>
   <div class="mono" style="margin-top:22px;font-size:15px">${String(i + 1).padStart(2, '0')}</div>
   <div style="font:500 26px 'Space Grotesk','Noto Serif SC',sans-serif;margin-top:4px">${esc(n.label)}</div></div>`
				})
				.join('')
			return `<div class="abs glass" style="left:96px;top:250px;width:1000px;height:560px;padding:44px 56px;${E.cardStyle(u, d)}">${brk}
 <div class="label" style="${E.blurIn(u, 0.12)}">${esc(s.kicker || 'How it works')}</div>
 <div style="font:400 58px ${SERIF};margin-top:10px;${E.blurIn(u, 0.2)}">${esc(s.title)} <span style="font-style:italic;color:var(--acc)">${esc(s.accent)}</span></div>
 <svg class="abs" style="left:0;top:0" width="1000" height="560"><defs><clipPath id="cp"><rect x="0" y="0" width="${200 + 600 * conn}" height="560"/></clipPath></defs>
 <path d="${PATH}" clip-path="url(#cp)" fill="none" stroke="#A898FF" stroke-width="2" stroke-dasharray="2 9" stroke-linecap="round" opacity=".9"/>${dots}</svg>
 ${nodes}</div>`
		},

		chapter: (c) => {
			var u = c.u,
				d = c.d,
				E = c.E,
				s = c.seg,
				lines = s.lines || []
			var p = eo(u / 0.45),
				o = clamp((u - (d - 0.35)) / 0.35),
				v = p * (1 - eio(o))
			return `<div class="abs" style="inset:0;background:rgba(14,15,18,${0.62 * v})"></div>
<div class="abs" style="left:160px;top:120px;right:160px;bottom:120px;opacity:${v};transform:scale(${1.04 - 0.04 * eo(u / 0.6)})"><div class="brk" style="inset:0"><i></i><i></i><i></i><i></i></div></div>
<div class="abs" style="left:260px;top:360px;opacity:${1 - eio(o)};transform:translateY(${-eio(o) * 14}px)">
 <div class="mono" style="font-size:24px;letter-spacing:.2em;${E.blurIn(u, 0.2)}">${esc(s.index)} <span style="color:#6E6F7B">/ ${esc(s.total)}</span></div>
 <div style="font:400 168px/0.95 ${SERIF};color:#F4F4F6;margin-top:26px;letter-spacing:-.02em"><div style="${E.blurIn(u, 0.3, 0.45)}">${esc(lines[0])}</div><div style="font-style:italic;color:var(--acc);text-shadow:0 0 40px var(--accGlow);${E.blurIn(u, 0.48, 0.45)}">${esc(lines[1])}</div></div>
 <div class="label" style="margin-top:40px;${E.blurIn(u, 0.75)}">${esc(s.label)}</div></div>`
		},
	}

	// ---- clip and source-card (clips-v1) ----
	var sourceRow = (s, style) =>
		`<div class="abs glass" style="${style};padding:14px 22px;display:flex;gap:14px;align-items:baseline">${brk}<span class="label" style="font-size:15px">Source</span><span style="font:500 22px 'Space Grotesk',sans-serif">${esc(s.source.replace(/^Source:\s*/i, ''))}</span></div>`
	var creditRow = (E, s, style, u) =>
		`<div class="abs glass" style="${style};padding:14px 22px;display:flex;align-items:center;gap:16px;${E.blurIn(u, 0.3)}">${brk}<span style="width:10px;height:10px;border-radius:50%;background:var(--acc);box-shadow:0 0 12px var(--acc)"></span><span style="font:400 30px ${SERIF}">${esc(s.credit)}</span><span class="mono" style="font-size:14px;color:var(--mute)">${E.licence(s)}</span></div>`

	components.clip = (c) => {
		var u = c.u,
			d = c.d,
			E = c.E,
			s = c.seg
		if (s.layout === 'inset') {
			const v = env(u, d, 0.55, 0.25),
				ry = -16 - (1 - v.e) * 22,
				tx = (1 - v.e) * 90
			return `<div class="abs" style="left:880px;top:170px;width:900px;height:540px;perspective:1800px;opacity:${v.v}">
 <div style="width:100%;height:100%;transform:translateX(${tx}px) rotateY(${ry}deg) rotateX(5deg);transform-origin:left center;border-radius:16px;padding:10px;background:var(--glass);border:1.5px solid var(--acc);box-shadow:0 0 0 1px rgba(168,152,255,.25),0 0 ${30 + 30 * v.e}px rgba(168,152,255,.45),0 40px 80px rgba(0,0,0,.45)">
  <div style="width:100%;height:100%;border-radius:9px;overflow:hidden">${E.clipPicture(s, u)}</div></div></div>
 <div style="opacity:${v.v}">${creditRow(E, s, 'left:930px;top:760px', u)}</div>`
		}
		// Full-bleed: a hard cut in and out. The credit chip follows 300 ms after the cut.
		return `<div class="abs" style="inset:0">${E.clipPicture(s, u)}</div>
<div class="abs" style="inset:0;box-shadow:inset 0 0 220px rgba(0,0,0,.55)"></div>
<div class="abs" style="left:70px;top:60px;right:70px;bottom:60px"><div class="brk" style="inset:0"><i></i><i></i><i></i><i></i></div></div>
<div class="abs glass" style="left:110px;bottom:110px;padding:18px 26px 18px 22px;display:flex;align-items:center;gap:20px;${E.blurIn(u, 0.3)}">
 <span style="width:12px;height:12px;border-radius:50%;background:var(--acc);box-shadow:0 0 14px var(--acc)"></span>
 <div><div class="label" style="font-size:15px">${s.generated ? 'AI clip' : 'Archive clip'}</div><div style="font:400 40px/1.05 ${SERIF};margin-top:4px">${esc(s.credit)}</div></div>
 <div class="mono" style="font-size:15px;margin-left:16px;align-self:flex-end;color:var(--mute)">${E.licence(s)}</div></div>`
	}

	components.source = (c) => {
		var u = c.u,
			d = c.d,
			E = c.E,
			s = c.seg
		var v = env(u, d)
		if (s.kind === 'article')
			return `<div class="abs" style="left:90px;top:120px;width:960px;height:760px;perspective:2000px;opacity:${v.v};transform:translateY(${(1 - v.e) * 12 - v.o * 6}px)">
 <div style="width:100%;height:100%;transform:rotateY(6deg) rotateX(2deg);transform-origin:right center;border-radius:16px;padding:10px;background:var(--glass);border:1.5px solid var(--acc);box-shadow:0 0 50px rgba(168,152,255,.35),0 40px 80px rgba(0,0,0,.45)">
  <div style="width:100%;height:100%;border-radius:9px;overflow:hidden">${E.article(s, u)}</div></div></div>
 <div style="opacity:${v.v}">${sourceRow(s, 'left:110px;top:910px')}</div>`
		var head = [s.org, s.date]
			.filter(Boolean)
			.map((x) => esc(String(x).toUpperCase()))
			.join(' — ')
		return `<div class="abs glass" style="left:110px;top:200px;width:1060px;padding:52px 60px 46px;${E.cardStyle(u, d)}">${brk}
 ${head ? `<div class="mono" style="font-size:17px;letter-spacing:.16em">${head}</div>` : ''}
 <div style="font:400 74px/1.08 ${SERIF};margin-top:26px;letter-spacing:-.01em">“${E.markText(s.text, s, u)}”</div>
 ${s.who ? `<div style="font:500 22px 'Space Grotesk',sans-serif;margin-top:34px">${esc(s.who)}</div>` : ''}
 <div style="margin-top:26px;padding-top:18px;border-top:1px solid var(--line);display:flex;gap:14px;align-items:baseline"><span class="label" style="font-size:15px">Source</span><span style="font:400 19px 'Space Grotesk',sans-serif;color:#C9C9D3">${esc(s.source.replace(/^Source:\s*/i, ''))}</span></div></div>`
	}

	OverlayStyles.theme('graphite', {
		glass: GLASS,
		// Highlight mark: solid violet marker with a soft glow, ink #121317 on it (7.6:1). The sweep grows its width.
		hl: {
			ink: '#121317',
			padx: 6,
			top: -1,
			italic: false,
			paint: (p) =>
				`background:#A898FF;border-radius:5px;box-shadow:0 0 ${18 * p}px rgba(168,152,255,.55)`,
		},
		defaults: { quote: 0 },
		css: css,
		components: components,
		// Chapter title: the footage behind it blurs 22px, darkens and pushes in slightly.
		footageFx: (v) =>
			v > 0
				? {
						filter: `blur(${22 * v}px) brightness(${1 - 0.45 * v}) saturate(${1 - 0.3 * v})`,
						scale: 1 + 0.08 * v,
					}
				: { filter: 'none', scale: 1 },
	})
})()
