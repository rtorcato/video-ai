/* Overlay style B, Broadsheet: light, editorial. Registers "broadsheet" with overlay_styles.js.
 *
 * Colour: white cards #FFFFFF with a soft drop shadow, ink #15171B (6px top rule), captions #5A5F69, emerald accent
 * #0B7A55, chapter page #F3F4F2. Fonts: Newsreader (words, titles; italic + 4px underline for the current word),
 * Inter Tight (kickers, caps 0.16-0.18em), IBM Plex Mono (timecodes, figures); CJK falls back to Noto Serif SC (serif
 * role) and Noto Sans SC (label role). Shape: square corners, hairline rules, a thin-line waveform under a rule, the
 * screen as a printed photo (white border, -2.4deg tilt, "FIG." caption), outlined ring nodes with numbered dots on a
 * dotted line, a red REC dot only as a timecode marker.
 * Motion: a 500 ms slide-up of the card, rules draw left to right, exit 200 ms.
 *
 * Contrast to keep (computed): emerald on white 5.34:1, emerald on the chapter page 4.84:1, caption grey on white
 * 6.41:1, ink on white 17.9:1. tests/test_overlay_styles.py checks the tokens below. Cards are opaque, so there is no
 * glass opacity to hold.
 */
;(() => {
	var INK = '#15171B',
		MUTE = '#5A5F69',
		ACC = '#0B7A55',
		PAPER = '#FFFFFF',
		PAGE = '#F3F4F2',
		DIM = '#D3D5DA',
		REC = '#C2312B'
	var H = OverlayStyles.helpers,
		eo = H.eo,
		clamp = H.clamp
	var SERIF = "'Newsreader','Noto Serif SC',serif"
	var SANS = "'Inter Tight','Noto Sans SC',sans-serif"
	var MONO = "'IBM Plex Mono','Noto Sans SC',monospace"
	var CJK = /[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uac00-\ud7af]/

	var css =
		`.ovs-broadsheet{--paper:${PAPER};--ink:${INK};--mute:${MUTE};--acc:${ACC};--page:${PAGE}}` +
		'.ovs-broadsheet .card{background:var(--paper);color:var(--ink);box-shadow:0 22px 50px rgba(10,12,16,.22),0 2px 6px rgba(10,12,16,.12)}' +
		`.ovs-broadsheet .kicker{font:600 17px ${SANS};letter-spacing:.18em;text-transform:uppercase;color:var(--acc)}` +
		`.ovs-broadsheet .mono{font:500 17px ${MONO};color:var(--mute)}` +
		'.ovs-broadsheet .rule{position:absolute;left:0;transform-origin:0 50%}' +
		'.ovs-broadsheet .app .kpi,.ovs-broadsheet .app .chart{border-radius:0}' +
		'.ovs-broadsheet .app .body{padding:20px 24px;gap:26px 14px}.ovs-broadsheet .app .chart{min-height:0;overflow:hidden}'

	var ICON = {
		plan: (c) =>
			`<svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="1.5" stroke-linecap="round"><circle cx="5" cy="6" r="1.2"/><circle cx="5" cy="12" r="1.2"/><circle cx="5" cy="18" r="1.2"/><path d="M9.5 6H20M9.5 12H20M9.5 18H16"/></svg>`,
		doc: (c) =>
			`<svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h4"/></svg>`,
		home: (c) =>
			`<svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"><path d="M3.5 11 12 4l8.5 7"/><path d="M6 9.5V20h12V9.5M10 20v-5h4v5"/></svg>`,
	}

	function esc(s) {
		return String(s === undefined ? '' : s).replace(
			/[&<>"]/g,
			(m) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[m]
		)
	}
	function tc(t) {
		var s = Math.max(0, Math.floor(t))
		return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
	}
	// Enter: 500 ms slide-up. Exit: 200 ms. u is seconds since the overlay started, d its length.
	function rise(u, d, dist) {
		var e = eo(u / 0.5),
			o = clamp((u - (d - 0.2)) / 0.2)
		return { e: e, o: o, v: e * (1 - o), y: (1 - e) * (dist === undefined ? 64 : dist) - o * 6 }
	}
	// A rule that draws left to right from t0 over dur seconds; the card's own exit hides it.
	function rule(u, _d, t0, dur, style) {
		var p = eo((u - t0) / (dur || 0.5))
		return `<div class="rule" style="${style};transform:scaleX(${p})"></div>`
	}
	function fade(u, t0, dur) {
		return eo((u - t0) / (dur || 0.35))
	}

	var components = {
		lower: (c) => {
			var u = c.u,
				d = c.d,
				s = c.seg
			var r = rise(u, d)
			return `<div class="abs card" style="left:110px;top:800px;display:flex;align-items:stretch;opacity:${r.v};transform:translateY(${r.y}px)">
 <div style="width:10px;background:var(--acc);transform:scaleY(${eo((u - 0.1) / 0.5)});transform-origin:50% 100%"></div>
 <div style="padding:22px 36px 24px 28px"><div style="font:600 56px/1 ${SERIF};letter-spacing:-.01em;opacity:${fade(u, 0.15)}">${esc(s.name)}</div>
 <div style="font:500 18px ${SANS};letter-spacing:.16em;text-transform:uppercase;color:var(--mute);margin-top:12px;opacity:${fade(u, 0.3)}">${esc(s.role)}</div></div>
 ${
		s.tag
			? `<div style="border-left:1px solid ${DIM};padding:22px 26px;display:flex;flex-direction:column;justify-content:space-between;opacity:${fade(u, 0.45)}"><span class="mono" style="font-size:14px">NO.</span><span style="font:italic 400 40px ${SERIF}">${esc(s.tag)}</span></div>`
			: ''
 }</div>`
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
			// Words appear on their transcript timestamp. Upcoming words stay dim; the current word takes the emerald
			// accent, a 4px underline and italics (no italics for CJK: they would be synthetic), so it never relies on
			// colour alone; a key word stays italic emerald once spoken.
			var words = W.map((w, i) => {
				var cjk = CJK.test(w.w),
					col = i < cur ? 'var(--ink)' : DIM,
					st = ''
				if (i === cur) {
					col = 'var(--acc)'
					st = `${cjk ? '' : 'font-style:italic;'}text-decoration:underline;text-decoration-thickness:4px;text-underline-offset:12px;`
				} else if (i < cur && w.key) {
					col = 'var(--acc)'
					st = cjk ? '' : 'font-style:italic;'
				}
				return `<span style="display:inline-block;color:${col};${st}">${esc(w.w)}</span>`
			}).join(' ')
			// Waveform: thin lines under a rule, drawn from the real audio level across this overlay; the played part is emerald.
			var n = 96,
				bars = '',
				played = clamp((t - s.start) / Math.max(0.001, d))
			for (let i = 0; i < n; i++) {
				const tt = s.start + ((i + 0.5) / n) * d,
					lv = E.level(Math.round(tt * E.rmsFps)),
					h = Math.max(
						3,
						Math.round(46 * (0.25 + 0.75 * Math.sin((Math.PI * (i + 0.5)) / n) ** 0.5) * lv)
					)
				bars += `<i style="display:block;flex:none;width:2px;height:${h}px;background:${(i + 0.5) / n <= played ? ACC : '#C9CCD2'}"></i>`
			}
			var r = rise(u, d)
			return `<div class="abs card" style="left:110px;top:360px;width:840px;padding:40px 52px 38px;opacity:${r.v};transform:translateY(${r.y}px)">
 ${rule(u, d, 0.05, 0.55, `top:0;width:100%;height:6px;background:${INK}`)}
 <div style="display:flex;justify-content:space-between;align-items:baseline;opacity:${fade(u, 0.15)}"><span class="kicker">${esc(s.label || 'On the record')}</span><span class="mono" style="font-size:15px"><span style="color:${REC}">●</span> ${tc(t)}</span></div>
 <div style="font:400 84px/1.04 ${SERIF};letter-spacing:-.015em;margin-top:18px">${words}</div>
 <div style="margin-top:30px;position:relative;padding-top:18px;opacity:${fade(u, 0.3)}">${rule(u, d, 0.3, 0.6, `top:0;width:100%;height:1px;background:${DIM}`)}
  <div style="display:flex;align-items:center;justify-content:space-between;height:48px">${bars}</div></div></div>`
		},

		inset: (c) => {
			var u = c.u,
				d = c.d,
				E = c.E,
				s = c.seg
			var r = rise(u, d),
				screen = s.image
					? `<img src="${esc(s.image)}" style="width:100%;height:100%;object-fit:cover;display:block">`
					: E.placeholderScreen(u, s.url)
			var bd = s.badge,
				bp = rise(u - 1.4, d - 1.4)
			var badge = bd
				? `<div class="abs card" style="left:1560px;top:700px;padding:14px 22px;border-left:6px solid var(--acc);opacity:${u < 1.4 ? 0 : bp.v};transform:translateY(${u < 1.4 ? 0 : bp.y * 0.5}px) rotate(1.5deg)">
 <div style="font:600 40px ${SERIF}">${esc(bd.value)}</div><div class="mono" style="font-size:14px">${esc(bd.label)}</div></div>`
				: ''
			var cap = s.caption || s.url || s.label
			return `<div class="abs" style="left:900px;top:150px;width:860px;opacity:${r.v};transform:translateY(${r.y}px) rotate(-2.4deg)">
 <div class="card" style="padding:18px 18px 22px"><div style="height:520px;overflow:hidden">${screen}</div>
 <div style="font:italic 400 24px ${SERIF};color:var(--mute);margin-top:16px;opacity:${fade(u, 0.5)}"><span style="font:600 16px ${SANS};letter-spacing:.14em;color:var(--ink);font-style:normal;margin-right:12px">${esc(s.fig || 'FIG. 2')}</span>${esc(cap)}</div></div></div>
 ${badge}`
		},

		diagram: (c) => {
			var u = c.u,
				d = c.d,
				s = c.seg
			var conn = eo((u - 1.0) / 1.0)
			var nodes = (s.nodes || [])
				.slice(0, 3)
				.map((n, i) => {
					var t0 = 0.55 + i * 0.28,
						p = eo((u - t0) / 0.4),
						hot = i === 1,
						col = hot ? ACC : INK
					return `<div class="abs" style="left:${200 + 300 * i - 80}px;top:250px;width:160px;text-align:center;opacity:${p};transform:translateY(${(1 - p) * 14}px)">
  <div style="width:160px;height:160px;border-radius:50%;border:2px solid ${INK};background:#fff;display:grid;place-items:center;position:relative">${(ICON[n.icon] || ICON.doc)(col)}
   <span style="position:absolute;top:-6px;right:-6px;width:44px;height:44px;border-radius:50%;background:${col};color:#fff;display:grid;place-items:center;font:500 16px ${MONO}"><b style="font-weight:500">${String(i + 1).padStart(2, '0')}</b></span></div>
  <div style="font:${hot ? 'italic ' : ''}400 32px ${SERIF};margin-top:20px;color:${col}">${esc(n.label)}</div></div>`
				})
				.join('')
			var r = rise(u, d)
			return `<div class="abs card" style="left:96px;top:240px;width:1000px;height:580px;padding:44px 56px;opacity:${r.v};transform:translateY(${r.y}px)">
 ${rule(u, d, 0.05, 0.55, `top:0;width:100%;height:6px;background:${INK}`)}
 <div class="kicker" style="opacity:${fade(u, 0.15)}">${esc(s.kicker || 'How it works')}</div>
 <div style="font:400 58px ${SERIF};margin-top:8px;letter-spacing:-.01em;opacity:${fade(u, 0.22)}">${esc(s.title)} <span style="${CJK.test(s.accent || '') ? '' : 'font-style:italic;'}color:var(--acc)">${esc(s.accent)}</span></div>
 <svg class="abs" style="left:0;top:0" width="1000" height="580"><line x1="200" y1="330" x2="${200 + 600 * conn}" y2="330" stroke="${INK}" stroke-width="2" stroke-dasharray="2 8" stroke-linecap="round"/></svg>
 ${nodes}
 <div class="mono abs" style="left:56px;bottom:34px;font-size:14px;opacity:${fade(u, 1.2)}">${esc(s.source || '')}</div></div>`
		},

		chapter: (c) => {
			var u = c.u,
				d = c.d,
				E = c.E,
				s = c.seg,
				lines = s.lines || []
			// The paper page slides up over the footage in 500 ms, then fades out in 200 ms.
			var r = rise(u, d, 90),
				cjk1 = CJK.test(lines[1] || '')
			var still = s.still || E.frame(s.start)
			var numeral = String(s.index === undefined ? '' : s.index)
			return `<div class="abs" style="inset:0;background:${PAGE};opacity:${r.v};transform:translateY(${r.y}px)">
 ${rule(u, d, 0.1, 0.7, `left:140px;width:1640px;top:140px;height:2px;background:${INK}`)}
 ${rule(u, d, 0.2, 0.7, `left:140px;width:1640px;bottom:140px;height:1px;background:${INK}`)}
 <div class="abs mono" style="left:140px;top:160px;font-size:18px;color:${INK};opacity:${fade(u, 0.3)}">CHAPTER ${esc(numeral)} / ${esc(s.total)}</div>
 <div class="abs mono" style="right:140px;top:160px;font-size:18px;opacity:${fade(u, 0.3)}">${tc(s.start)}</div>
 <div class="abs" style="left:140px;top:300px;font:italic 400 340px/0.8 ${SERIF};color:var(--acc);opacity:${fade(u, 0.3, 0.5)}">${esc(numeral)}</div>
 <div class="abs" style="left:140px;top:640px;font:400 128px/0.95 ${SERIF};color:${INK};letter-spacing:-.025em;opacity:${fade(u, 0.45, 0.5)}">${esc(lines[0])}<br><span style="${cjk1 ? '' : 'font-style:italic;'}">${esc(lines[1])}</span></div>
 ${s.label ? `<div class="abs" style="left:140px;top:962px;font:500 18px ${SANS};letter-spacing:.16em;text-transform:uppercase;color:var(--mute);opacity:${fade(u, 0.7)}">${esc(s.label)}</div>` : ''}
 <div class="abs card" style="right:140px;top:250px;width:560px;padding:14px;transform:rotate(1.6deg);opacity:${fade(u, 0.5, 0.5)}"><div style="height:315px;overflow:hidden;background:#E6E8EC">${still ? `<img src="${esc(still)}" style="width:100%;height:100%;object-fit:cover;object-position:50% 20%;display:block">` : ''}</div>
 ${s.next ? `<div style="font:italic 400 20px ${SERIF};color:var(--mute);margin-top:10px">${esc(s.next)}</div>` : ''}</div></div>`
		},
	}

	// ---- clip and source-card (clips-v1) ----
	var srcLine = (s) => esc(s.source.replace(/^Source:\s*/i, ''))

	components.clip = (c) => {
		var u = c.u,
			d = c.d,
			E = c.E,
			s = c.seg
		if (s.layout === 'inset') {
			const r = rise(u, d)
			return `<div class="abs" style="left:900px;top:150px;width:860px;opacity:${r.v};transform:translateY(${r.y}px) rotate(-2.4deg)">
 <div class="card" style="padding:18px 18px 22px"><div style="height:480px;overflow:hidden">${E.clipPicture(s, u)}</div>
 <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:16px;opacity:${fade(u, 0.5)}"><div style="font:italic 400 26px ${SERIF};color:var(--ink)"><span style="font:600 16px ${SANS};letter-spacing:.14em;color:var(--acc);font-style:normal;margin-right:12px">${s.generated ? 'AI CLIP' : 'ARCHIVE'}</span>${esc(s.credit)}</div>
 <span class="mono" style="font-size:14px">${E.licence(s)}</span></div></div></div>`
		}
		// Full-bleed: a hard cut in and out. The credit tab follows 300 ms after the cut.
		return `<div class="abs" style="inset:0">${E.clipPicture(s, u)}</div>
<div class="abs card" style="left:110px;bottom:100px;display:${u < 0.3 ? 'none' : 'flex'};align-items:stretch;opacity:${fade(u, 0.3, 0.25)}">
 <div style="width:10px;background:var(--acc)"></div>
 <div style="padding:18px 30px 20px 24px"><div class="kicker" style="font-size:15px">${s.generated ? 'AI clip' : 'Archive'}</div><div style="font:italic 400 40px/1.1 ${SERIF};margin-top:4px">${esc(s.credit)}</div></div>
 <div style="border-left:1px solid ${DIM};padding:18px 24px;display:flex;align-items:flex-end"><span class="mono" style="font-size:14px">${E.licence(s)}</span></div></div>`
	}

	components.source = (c) => {
		var u = c.u,
			d = c.d,
			E = c.E,
			s = c.seg
		var r = rise(u, d)
		if (s.kind === 'article')
			return `<div class="abs" style="left:100px;top:110px;width:940px;opacity:${r.v};transform:translateY(${r.y}px) rotate(-1.6deg)">
 <div class="card" style="padding:16px 16px 20px"><div style="height:690px;overflow:hidden;border:1px solid #E3E5E9">${E.article(s, u)}</div>
 <div style="font:italic 400 22px ${SERIF};color:var(--mute);margin-top:14px"><span style="font:600 15px ${SANS};letter-spacing:.14em;color:var(--ink);font-style:normal;margin-right:12px">SOURCE</span>${srcLine(s)}</div></div></div>`
		// Quote: a full paper page between ink rules; the rules draw left to right.
		var head = [s.org, s.date].filter(Boolean).map((x) => esc(String(x).toUpperCase()))
		return `<div class="abs" style="inset:0;background:${PAGE};opacity:${r.v}"></div>
${rule(u, d, 0.1, 0.5, `left:140px;right:140px;top:140px;border-top:2px solid ${INK}`)}${rule(u, d, 0.25, 0.5, `left:140px;right:140px;bottom:140px;border-top:1px solid ${INK}`)}
<div style="opacity:${r.v};transform:translateY(${r.y * 0.6}px)">
 ${head.length ? `<div class="abs" style="left:140px;top:160px;font:600 18px ${SANS};letter-spacing:.18em;color:var(--acc)">${head[0]}${head[1] ? ` <span style="color:${INK}">— ${head[1]}</span>` : ''}</div>` : ''}
 <div class="abs" style="left:126px;top:200px;font:italic 400 300px/1 ${SERIF};color:var(--acc)">“</div>
 <div class="abs" style="left:300px;top:290px;width:1380px;font:400 92px/1.1 ${SERIF};color:${INK};letter-spacing:-.02em">${E.markText(s.text, s, u)}</div>
 ${s.who ? `<div class="abs" style="left:300px;top:720px;font:600 26px ${SANS};color:${INK}">${esc(s.who)}</div>` : ''}
 <div class="abs mono" style="left:140px;bottom:96px;font-size:18px"><span style="color:${INK}">SOURCE:</span> ${srcLine(s)}</div></div>`
	}

	OverlayStyles.theme('broadsheet', {
		// Highlight mark: mint #C4E8D6 with a 4px emerald underline, ink on it (13.6:1); the phrase is italic. The sweep grows its width.
		hl: {
			ink: '#15171B',
			padx: 4,
			top: 0,
			italic: true,
			paint: () => 'background:#C4E8D6;box-shadow:inset 0 -4px 0 #0B7A55',
		},
		defaults: { quote: 50 },
		glass: null, // opaque paper cards: nothing to hold at 0.84
		css: css,
		components: components,
		// The chapter is its own paper page, so the footage behind it is left alone.
		footageFx: () => ({ filter: 'none', scale: 1 }),
	})
})()
