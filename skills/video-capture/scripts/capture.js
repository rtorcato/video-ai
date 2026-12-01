// Show a capture inside a card. capture.py writes <dir>/capture.meta.js; include it, then include this file:
//   <script src="captures/web/capture.meta.js"></script><script src="capture.js"></script>
//   const web = Capture.load('web', 'captures/web');        // name = the capture's folder name, then its path
//   ...in render(t):  web.show(document.querySelector('#shot'), t - sceneStart);
// Frames are plain preloaded images, so the page stays a pure function of t and render.py can film it.
window.Capture = (() => {
	function load(name, base) {
		const m = window.CAPTURES?.[name]
		if (!m) throw new Error(`capture "${name}" not found; include ${base}/capture.meta.js first`)
		const imgs = []
		for (let i = 1; i <= m.frames; i++) {
			const im = new Image()
			im.src = `${base}/frames/${String(i).padStart(5, '0')}.jpg`
			imgs.push(im)
		}
		return {
			meta: m,
			ready: () => Promise.all(imgs.map((im) => im.decode().catch(() => null))),
			show(el, t, loop) {
				let i = Math.floor(Math.max(0, t) * m.fps)
				i = loop ? i % m.frames : Math.min(i, m.frames - 1)
				if (el.getAttribute('src') !== imgs[i].getAttribute('src')) el.src = imgs[i].src
			},
		}
	}
	return { load }
})()
