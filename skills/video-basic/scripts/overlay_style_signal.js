/* Overlay style C, Signal: bold and flat. Registers "signal" with overlay_styles.js.
 *
 * Colour: lime #D4FF3A, black #0B0B0B, white, unplayed waveform #4A4A4A. Flat fills only: no blur, glow, transparency
 * or gradients (tests/test_overlay_styles.py fails if one appears). Fonts: Archivo 900 at 125% width, uppercase (words,
 * titles) and Space Mono bold (tags, numbers); CJK falls back to Noto Sans SC Black (OFL), which has no italics or caps
 * to fake. Shape: pills and circles, 4-6px black outlines, hard 10-16px offset shadows, 2-12deg tilts. Every caption
 * word is its own pill; upcoming words stay hidden and the current word is a bigger lime pill (size, colour and tilt
 * all change, so it never relies on colour alone).
 * Motion: 250 ms scale 0.8 to 1 with a slight overshoot, exit 200 ms scaling down; nothing fades.
 *
 * Contrast: black on lime and lime on black 17.0:1, black on white 19.8:1. This is the loudest style: it suits
 * Shorts-style clips more than a 15-minute interview.
 */
;(() => {
	var LIME = '#D4FF3A',
		BLK = '#0B0B0B',
		WHT = '#FFFFFF',
		OFF = '#4A4A4A'
	var H = OverlayStyles.helpers,
		eo = H.eo,
		back = H.back,
		clamp = H.clamp
	var DISP = "'Archivo','Noto Sans SC',sans-serif"
	var MONO = "'Space Mono','Noto Sans SC',monospace"
	var disp = `font-family:${DISP};font-weight:900;font-stretch:125%;text-transform:uppercase;letter-spacing:-.01em;line-height:.92`

	var css =
		`.ovs-signal{--lime:${LIME};--blk:${BLK};--wht:${WHT}}` +
		`.ovs-signal .disp{${disp}}` +
		`.ovs-signal .mono{font:700 20px ${MONO};letter-spacing:.02em}` +
		'.ovs-signal .app .kpi,.ovs-signal .app .chart{border-radius:0}' +
		'.ovs-signal .app .chart{min-height:0;overflow:hidden}'

	var ICON = {
		plan: (c) =>
			`<svg width="72" height="72" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.2" stroke-linecap="round"><circle cx="5" cy="6" r="1.2"/><circle cx="5" cy="12" r="1.2"/><circle cx="5" cy="18" r="1.2"/><path d="M9.5 6H20M9.5 12H20M9.5 18H16"/></svg>`,
		doc: (c) =>
			`<svg width="72" height="72" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h4"/></svg>`,
		home: (c) =>
			`<svg width="72" height="72" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"><path d="M3.5 11 12 4l8.5 7"/><path d="M6 9.5V20h12V9.5M10 20v-5h4v5"/></svg>`,
		mic: (c, s) =>
			`<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.4" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/></svg>`,
	}

	function esc(s) {
		return String(s === undefined ? '' : s).replace(
			/[&<>"]/g,
			(m) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[m]
		)
	}
	// Scale 0.8 -> 1 over 250 ms with a slight overshoot (u = seconds since it started); 0 before it starts.
	var pop = (u) => (u < 0 ? 0 : 0.8 + 0.2 * back(u / 0.25))
	// Exit: 200 ms scaling down to nothing, then gone. Returns the scale for an overlay u seconds in, d long.
	function scaleOf(u, d) {
		var o = clamp((u - (d - 0.2)) / 0.2)
		return o >= 1 ? 0 : pop(u) * (1 - 0.2 * o)
	}
	var scale = (u, d, origin) => {
		var k = scaleOf(u, d)
		return `transform:scale(${k});transform-origin:${origin || '50% 50%'};${k <= 0.001 ? 'visibility:hidden;' : ''}`
	}

	var components = {
		lower: (c) => {
			var u = c.u,
				d = c.d,
				s = c.seg
			var tag = s.tag
				? `<span class="mono" style="display:inline-block;background:${WHT};color:${BLK};border:4px solid ${BLK};border-radius:999px;padding:8px 22px;margin:6px 0 0 14px;transform:rotate(3deg)">${esc(s.tag)}</span>`
				: ''
			return `<div class="abs" style="left:110px;top:790px;${scale(u, d, '0 100%')}">
 <div class="disp" style="display:inline-block;background:${BLK};color:${WHT};border-radius:22px;padding:22px 34px 18px;font-size:64px;box-shadow:10px 10px 0 ${LIME}">${esc(s.name)}</div><br>
 <div class="mono" style="display:inline-block;background:${LIME};color:${BLK};border:4px solid ${BLK};border-radius:999px;padding:8px 22px;margin:6px 0 0 34px;transform:rotate(-2deg);text-transform:uppercase">${esc(s.role)}</div>${tag}</div>`
		},

		caption: (c) => {
			var u = c.u,
				d = c.d,
				t = c.t,
				E = c.E,
				s = c.seg,
				W = s.words || []
			var cur = -1
			W.forEach((w, i) => {
				if (t >= w.at) cur = i
			})
			// Words are separate pills that pop in on their transcript timestamp; upcoming ones are not drawn at all.
			// The current word is a bigger lime pill with a hard shadow and a tilt; spoken words shrink to white pills
			// (lime when marked key).
			var words = W.map((w, i) => {
				if (i > cur) return ''
				var k = pop(t - w.at)
				if (i === cur)
					return `<span class="disp" style="background:${LIME};color:${BLK};border:4px solid ${BLK};border-radius:999px;padding:18px 36px 14px;font-size:96px;transform:rotate(-3deg) scale(${k});box-shadow:10px 10px 0 ${BLK};margin-top:10px">${esc(w.w)}</span>`
				return `<span class="disp" style="background:${w.key ? LIME : WHT};color:${BLK};border:4px solid ${BLK};border-radius:999px;padding:14px 28px 12px;font-size:58px">${esc(w.w)}</span>`
			}).join('')
			// Waveform: bars across this overlay from the real audio level, played part lime, the rest #4A4A4A.
			var n = 30,
				bars = '',
				played = clamp((t - s.start) / Math.max(0.001, d))
			for (let i = 0; i < n; i++) {
				const tt = s.start + ((i + 0.5) / n) * d,
					lv = E.level(Math.round(tt * E.rmsFps)),
					h = Math.max(
						9,
						Math.round(56 * (0.3 + 0.7 * Math.sin((Math.PI * (i + 0.5)) / n) ** 0.6) * lv)
					)
				bars += `<i style="display:block;flex:none;width:9px;height:${h}px;border-radius:5px;background:${(i + 0.5) / n <= played ? LIME : OFF}"></i>`
			}
			return `<div class="abs" style="left:110px;top:300px;width:900px;${scale(u, d, '0 50%')}">
 <div style="display:flex;flex-wrap:wrap;gap:14px;align-items:center">${words}</div>
 <div style="display:inline-flex;align-items:center;gap:20px;background:${BLK};border-radius:999px;padding:14px 30px 14px 14px;margin-top:34px">
  <div style="width:64px;height:64px;border-radius:50%;background:${LIME};display:grid;place-items:center">${ICON.mic(BLK, 30)}</div>
  <div style="display:flex;align-items:center;gap:7px;height:56px">${bars}</div></div></div>`
		},

		inset: (c) => {
			var u = c.u,
				d = c.d,
				E = c.E,
				s = c.seg
			var screen = s.image
				? `<img src="${esc(s.image)}" style="width:100%;height:100%;object-fit:cover;display:block">`
				: E.placeholderScreen(u, s.url)
			var bd = s.badge,
				bu = u - 1.4
			var badge = bd
				? `<div class="abs disp" style="left:1660px;top:600px;width:200px;height:200px;border-radius:50%;background:${LIME};border:5px solid ${BLK};display:grid;place-items:center;text-align:center;font-size:40px;color:${BLK};transform:rotate(-12deg) scale(${bu < 0 ? 0 : Math.min(scaleOf(bu, d - 1.4), 1.2)})"><div>${esc(bd.value)}<br><span class="mono" style="font-size:18px">${esc(bd.label)}</span></div></div>`
				: ''
			return `<div class="abs" data-check-ignore style="left:930px;top:160px;width:860px;height:560px;border:6px solid ${BLK};border-radius:28px;overflow:hidden;box-shadow:16px 16px 0 ${LIME},16px 16px 0 6px ${BLK};transform:rotate(3.5deg) scale(${scaleOf(u, d)});${scaleOf(u, d) <= 0.001 ? 'visibility:hidden;' : ''}">${screen}</div>
 ${badge}`
		},

		diagram: (c) => {
			var u = c.u,
				d = c.d,
				s = c.seg
			var bar = eo((u - 0.7) / 0.9)
			var nodes = (s.nodes || [])
				.slice(0, 3)
				.map((n, i) => {
					var last = i === 2
					return `<div class="abs" style="left:${200 + 300 * i - 85}px;top:292px;width:170px;text-align:center;transform:scale(${pop(u - 0.3 - i * 0.28)})">
  <div style="width:170px;height:170px;border-radius:50%;background:${last ? WHT : BLK};border:5px solid ${BLK};display:grid;place-items:center">${(ICON[n.icon] || ICON.doc)(last ? BLK : LIME)}</div>
  <div class="disp" style="font-size:32px;margin:18px 0 0 -40px;width:250px;color:${BLK}">${esc(n.label)}</div></div>`
				})
				.join('')
			var arrows = [0, 1]
				.map((i) => {
					var p = clamp((bar * 600 - (150 + 300 * i)) / 60)
					return p <= 0
						? ''
						: `<svg class="abs" style="left:${335 + 300 * i}px;top:356px" width="40" height="42"><path d="M8 4 L30 21 L8 38" fill="none" stroke="${LIME}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/><path d="M8 4 L30 21 L8 38" fill="none" stroke="${BLK}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>`
				})
				.join('')
			return `<div class="abs" style="left:96px;top:230px;width:1010px;height:590px;background:${LIME};border:5px solid ${BLK};border-radius:36px;box-shadow:14px 14px 0 ${BLK};padding:44px 52px;${scale(u, d, '0 50%')}">
 <div class="mono" style="color:${BLK};text-transform:uppercase">${esc(s.kicker || 'How it works')}</div>
 <div class="disp" style="font-size:72px;color:${BLK};margin-top:12px">${esc(s.title)}<br>${esc(s.accent)}</div>
 <div class="abs" style="left:120px;width:${760 * bar}px;top:372px;height:10px;background:${BLK};border-radius:5px"></div>
 ${arrows}${nodes}</div>`
		},

		chapter: (c) => {
			var u = c.u,
				d = c.d,
				E = c.E,
				s = c.seg,
				lines = s.lines || []
			// A flat lime screen opens as a growing circle (250 ms) and closes the same way (200 ms): nothing fades.
			var o = clamp((u - (d - 0.2)) / 0.2),
				r = o > 0 ? 150 * (1 - o) : 150 * eo(u / 0.25)
			if (r <= 0.01) return ''
			var still = s.still || E.frame(s.start),
				focus = s.focus || '50% 10%'
			var k = pop(u - 0.1)
			return `<div class="abs" style="inset:0;background:${LIME};clip-path:circle(${r}% at 50% 50%)">
 <div class="abs disp" style="left:110px;top:60px;font-size:560px;color:${BLK};line-height:.85;transform:scale(${k});transform-origin:0 50%">${esc(s.index)}</div>
 <div class="abs mono" style="right:110px;top:100px;background:${BLK};color:${LIME};border-radius:999px;padding:12px 26px;text-transform:uppercase">Chapter ${esc(s.index)} / ${esc(s.total)}</div>
 <div class="abs disp" style="left:110px;top:610px;font-size:124px;color:${BLK};transform:scale(${pop(u - 0.2)});transform-origin:0 50%">${esc(lines[0])}<br><span style="background:${BLK};color:${LIME};border-radius:24px;padding:0 24px;display:inline-block;margin-top:10px">${esc(lines[1])}</span></div>
 <div class="abs" style="right:130px;top:190px;width:380px;height:380px;border-radius:50%;border:6px solid ${BLK};background:${still ? `url('${esc(still)}') ${focus}/250% auto no-repeat` : '#E6E8EC'};box-shadow:12px 12px 0 ${BLK};transform:scale(${pop(u - 0.3)})"></div>
 ${s.label ? `<div class="abs mono" style="left:110px;bottom:60px;color:${BLK};text-transform:uppercase">${esc(s.label)}</div>` : ''}</div>`
		},
	}

	// ---- clip and source-card (clips-v1) ----
	var srcLine = (s) => esc(s.source.replace(/^Source:\s*/i, ''))
	var hidden = (k) => (k <= 0.001 ? 'visibility:hidden;' : '')
	var creditPills = (E, s, size, pad) =>
		`<span class="disp" style="background:${BLK};color:${WHT};border-radius:${size > 40 ? 22 : 18}px;padding:${pad};font-size:${size}px">${esc(s.credit)}</span>
 <span class="mono" style="background:${WHT};color:${BLK};border:4px solid ${BLK};border-radius:999px;padding:6px 16px;font-size:15px;text-transform:uppercase">${E.licence(s)}</span>`

	components.clip = (c) => {
		var u = c.u,
			d = c.d,
			E = c.E,
			s = c.seg
		if (s.layout === 'inset') {
			const k = scaleOf(u, d)
			return `<div class="abs" data-check-ignore style="left:930px;top:160px;width:860px;height:520px;border:6px solid ${BLK};border-radius:28px;overflow:hidden;box-shadow:16px 16px 0 ${LIME},16px 16px 0 6px ${BLK};transform:rotate(3.5deg) scale(${k});${hidden(k)}">${E.clipPicture(s, u)}</div>
<div class="abs disp" style="left:850px;top:110px;width:150px;height:150px;border-radius:50%;background:${LIME};border:5px solid ${BLK};display:grid;place-items:center;font-size:34px;color:${BLK};transform:rotate(-12deg) scale(${k});${hidden(k)}">Clip</div>
<div class="abs" style="left:960px;top:760px;display:flex;gap:12px;align-items:center;transform:scale(${k});transform-origin:0 0;${hidden(k)}">${creditPills(E, s, 30, '14px 22px 11px')}</div>`
		}
		// Full-bleed: a hard cut in and out, nothing scales or fades. The pills pop in 300 ms after the cut.
		var p = pop(u - 0.3)
		return `<div class="abs" style="inset:0">${E.clipPicture(s, u)}</div>
<div class="abs" style="left:110px;bottom:100px;display:flex;align-items:center;gap:14px;transform:scale(${p});transform-origin:0 100%;${hidden(u < 0.3 ? 0 : p)}">
 <span class="mono" style="background:${LIME};color:${BLK};border:4px solid ${BLK};border-radius:999px;padding:10px 22px">● CLIP</span>
 <span class="disp" style="background:${BLK};color:${WHT};border-radius:22px;padding:18px 28px 14px;font-size:44px;box-shadow:8px 8px 0 ${LIME}">${esc(s.credit)}</span>
 <span class="mono" style="background:${WHT};color:${BLK};border:4px solid ${BLK};border-radius:999px;padding:8px 18px;font-size:16px;transform:rotate(-2deg);text-transform:uppercase">${E.licence(s)}</span></div>`
	}

	components.source = (c) => {
		var u = c.u,
			d = c.d,
			E = c.E,
			s = c.seg
		var k = scaleOf(u, d)
		if (s.kind === 'article')
			return `<div class="abs" data-check-ignore style="left:100px;top:110px;width:960px;height:740px;border:6px solid ${BLK};border-radius:28px;overflow:hidden;box-shadow:16px 16px 0 ${BLK};transform:rotate(-2deg) scale(${k});${hidden(k)}">${E.article(s, u)}</div>
<div class="abs" style="left:130px;top:880px;display:flex;gap:12px;align-items:center;transform:rotate(-1deg) scale(${k});transform-origin:0 0;${hidden(k)}">
 <span class="mono" style="background:${LIME};color:${BLK};border:4px solid ${BLK};border-radius:999px;padding:8px 20px">SOURCE</span>
 <span class="mono" style="background:${BLK};color:${WHT};border-radius:999px;padding:10px 22px;text-transform:uppercase">${srcLine(s)}</span></div>`
		// Quote: a black page that cuts in; its contents pop.
		var head = [s.org, s.date]
			.filter(Boolean)
			.map((x) => esc(String(x).toUpperCase()))
			.join(' / ')
		return `<div class="abs" style="inset:0;background:${BLK}"></div>
<div class="abs" style="inset:0;transform:scale(${k});${hidden(k)}">
 ${head ? `<div class="abs mono" style="left:110px;top:100px;background:${LIME};color:${BLK};border-radius:999px;padding:12px 26px">${head}</div>` : ''}
 <div class="abs disp" style="left:96px;top:150px;font-size:300px;color:${LIME}">“</div>
 <div class="abs disp" style="left:110px;top:340px;width:1700px;font-size:98px;line-height:1.08;color:${WHT}">${E.markText(s.text, s, u)}</div>
 ${s.who ? `<div class="abs mono" style="left:110px;top:810px;color:${WHT};font-size:24px;text-transform:uppercase">— ${esc(s.who)}</div>` : ''}
 <div class="abs mono" style="left:110px;bottom:90px;display:flex;gap:12px;align-items:center"><span style="background:${WHT};color:${BLK};border-radius:999px;padding:8px 20px">SOURCE</span><span style="color:${LIME}">${srcLine(s)}</span></div></div>`
	}

	OverlayStyles.theme('signal', {
		// Highlight mark: a lime pill with a 3px black outline, black on it (17.0:1). The sweep grows its width.
		hl: {
			ink: BLK,
			padx: 8,
			top: -3,
			italic: false,
			paint: () => `background:${LIME};border:3px solid ${BLK};border-radius:999px`,
		},
		defaults: { quote: 50 },
		glass: null, // flat fills only: no glass to hold at 0.84
		css: css,
		components: components,
		// The chapter is a full lime screen, so the footage behind it is left alone.
		footageFx: () => ({ filter: 'none', scale: 1 }),
	})
})()
