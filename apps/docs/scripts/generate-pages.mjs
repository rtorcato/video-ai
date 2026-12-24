// Builds the docs pages that come straight from the repo, so the site can't fall
// behind it. Run before every start/build (see package.json). Everything it writes
// is gitignored:
//
//   content/docs/guides/<slug>.md   docs/*.md, with repo-relative links rewritten
//   content/docs/skills/<name>.md   skills/<name>/SKILL.md
//   content/styles/<name>.mdx       one page per style (Styles table + template tokens)
//   .generated/styles.json          style data for the homepage and style pages
//   static/img/gifs/                the style preview GIFs from docs/
//   static/fonts/                   the vendored OFL fonts, for the font samples
import {
	cpSync,
	existsSync,
	mkdirSync,
	readdirSync,
	readFileSync,
	rmSync,
	writeFileSync,
} from 'node:fs'
import { dirname, join, normalize, relative } from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = fileURLToPath(new URL('.', import.meta.url))
const APP = join(HERE, '..')
const ROOT = join(APP, '../..')
const REPO = 'https://github.com/rtorcato/video-ai'
const BASE = '/video-ai/'
const MEDIA = 'https://media.torcato.dev/video-ai/styles'

const CONTENT = join(APP, 'content')
const GUIDES_OUT = join(CONTENT, 'docs/guides')
const SKILLS_OUT = join(CONTENT, 'docs/skills')
const STYLES_OUT = join(CONTENT, 'styles')
const DATA_OUT = join(APP, '.generated')
const GIFS_OUT = join(APP, 'static/img/gifs')
const FONTS_OUT = join(APP, 'static/fonts')

const read = (p) => readFileSync(p, 'utf8')

// ---------- Guides ----------

/** docs/<FILE>.md -> slug and sidebar label. Order is the sidebar order. */
export const GUIDES = [
	{ file: 'CHOOSE-YOUR-EDITOR.md', slug: 'choose-your-editor', label: 'Choose your editor' },
	{ file: 'ADD-A-STYLE.md', slug: 'adding-a-style', label: 'Adding a new style' },
	{ file: 'COPY-A-STYLE.md', slug: 'copying-a-style', label: 'Copying a style you like' },
	{ file: 'EDITING-BASIC.md', slug: 'editing-basic', label: 'Editing a video-basic video' },
	{ file: 'EDITING-PRO.md', slug: 'editing-in-resolve', label: 'Editing in DaVinci Resolve' },
	{ file: 'EDITING-CAPCUT.md', slug: 'editing-in-capcut', label: 'Editing in CapCut' },
	{ file: 'EDITING-FCP.md', slug: 'editing-in-final-cut-pro', label: 'Editing in Final Cut Pro' },
	{ file: 'REMOTION.md', slug: 'remotion', label: 'Remotion export (optional)' },
]
const SKILL_NAMES = ['video-basic', 'video-pro', 'video-capture', 'video-voice']

// Short labels for the step rail on a guide, where the h2 is too long for a tile.
const RAIL = {
	'adding-a-style': [
		['Get a board', 'design first'],
		['Copy a template', 'closest look'],
		['Tokens + contrast', 'both themes'],
		['Beat builders', 'render(t) pure'],
		['Register', '4 places'],
		['Render + compare', 'vs the board'],
	],
}

/**
 * Rewrites a markdown link target found in `fromFile` (repo-relative): another guide
 * becomes a doc link, anything else in the repo becomes a GitHub URL.
 * `docDir` is the folder of the generated page, relative to content/docs.
 */
function rewriteTarget(target, fromFile, docDir) {
	if (/^(https?:|mailto:|#)/.test(target)) return target
	const [path, hash = ''] = target.split('#')
	const repoPath = normalize(join(dirname(fromFile), path))
	const anchor = hash ? `#${hash}` : ''
	const guide = GUIDES.find((g) => `docs/${g.file}` === repoPath)
	if (guide) return `${relative(docDir, `guides/${guide.slug}.md`) || `${guide.slug}.md`}${anchor}`
	const skill = SKILL_NAMES.find((s) => `skills/${s}/SKILL.md` === repoPath)
	if (skill) return `${relative(docDir, `skills/${skill}.md`)}${anchor}`
	if (repoPath.startsWith('..')) return target
	const kind = existsSync(join(ROOT, repoPath)) && !repoPath.includes('.') ? 'tree' : 'blob'
	return `${REPO}/${kind}/main/${repoPath}${anchor}`
}

/** Rewrites inline links and images outside fenced code. */
function rewriteLinks(md, fromFile, docDir) {
	let inFence = false
	return md
		.split('\n')
		.map((line) => {
			if (/^\s*(```|~~~)/.test(line)) inFence = !inFence
			if (inFence) return line
			return line.replace(
				/(!?\[[^\]]*\])\(([^)\s]+)\)/g,
				(_, text, target) => `${text}(${rewriteTarget(target, fromFile, docDir)})`
			)
		})
		.join('\n')
}

function stripH1(md) {
	const m = md.match(/^#\s+(.+)\n+/)
	return m ? { title: m[1].trim(), body: md.slice(m[0].length) } : { title: '', body: md }
}

const slugify = (s) =>
	s
		.toLowerCase()
		.replace(/[`*_]/g, '')
		.replace(/[^a-z0-9]+/g, '-')
		.replace(/^-|-$/g, '')

const yaml = (s) => JSON.stringify(s)

/** First paragraph of a body, as plain text for the description. */
function firstParagraph(body) {
	const para = body.split(/\n\s*\n/).find((p) => p.trim() && !p.startsWith('#')) ?? ''
	return para
		.replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
		.replace(/[`*]/g, '')
		.replace(/\s+/g, ' ')
		.trim()
}

/**
 * Numbered h2s ("## 1. Get a board first") get an explicit `step-N-...` id: the CSS
 * draws the number as a badge (and in the TOC), and the step rail links to them.
 */
function numberSteps(body) {
	const steps = []
	const out = body.replace(/^## (\d+)\. (.+)$/gm, (_, n, text) => {
		const id = `step-${n}-${slugify(text)}`
		steps.push({ n: Number(n), text: text.trim(), id })
		return `## ${text.trim()} {#${id}}`
	})
	return { body: out, steps }
}

function railHtml(slug, steps) {
	if (steps.length < 3) return ''
	const labels = RAIL[slug]
	const tiles = steps
		.map((s, i) => {
			const [title, sub] = labels?.[i] ?? [s.text.replace(/[`*]/g, ''), '']
			const n = String(s.n).padStart(2, '0')
			return `<a href="#${s.id}"><i>${n}</i><b>${title}</b>${sub ? `<span>${sub}</span>` : ''}</a>`
		})
		.join('')
	return `<nav class="vai-rail" aria-label="Steps">${tiles}</nav>\n\n`
}

function readMinutes(md) {
	return Math.max(1, Math.round(md.split(/\s+/).length / 220))
}

/** Extras the mockup adds to one guide: the admonition and the base-template grid. */
function guideExtras(slug, body, styles) {
	if (slug !== 'adding-a-style') return body
	let out = body.replace(
		/^This is for adding a look to the repo\. To make one video look like a channel you like, use (\[[^\]]+\]\([^)]+\)) instead\.$/m,
		(_, link) =>
			`:::tip[Making one video look like a channel you like?]\n\nUse ${link} instead. This page is for adding a look to the repo.\n\n:::`
	)
	const grid = styles
		.filter((s) => s.name !== 'default')
		.map(
			(s) =>
				`<a href="${BASE}styles/${s.name}"><img src="${BASE}img/styles/${s.name}-poster.png" alt="" loading="lazy" /><span><b>${s.name}</b><span>${s.base}</span></span></a>`
		)
		.join('')
	out = out.replace(
		/^(Ledger is a good base for flat, typographic looks\..*)$/m,
		`<div class="vai-base">${grid}</div>\n\n$1`
	)
	return out
}

function generateGuides(styles) {
	rmSync(GUIDES_OUT, { recursive: true, force: true })
	mkdirSync(GUIDES_OUT, { recursive: true })
	GUIDES.forEach((g, i) => {
		const src = join(ROOT, 'docs', g.file)
		if (!existsSync(src)) return
		const raw = read(src)
		const { title, body } = stripH1(raw)
		const numbered = numberSteps(rewriteLinks(body, `docs/${g.file}`, 'guides'))
		const withExtras = guideExtras(g.slug, numbered.body, styles)
		const lines = [
			'---',
			`title: ${yaml(title || g.label)}`,
			`sidebar_label: ${yaml(g.label)}`,
			`sidebar_position: ${i + 1}`,
			`description: ${yaml(firstParagraph(body))}`,
			`custom_edit_url: ${REPO}/edit/main/docs/${g.file}`,
			'---',
			'',
			`# ${title || g.label}`,
			'',
			`<div class="vai-meta"><span>Guide</span><span>~${readMinutes(raw)} min read</span><span>From <code>docs/${g.file}</code></span></div>`,
			'',
			railHtml(g.slug, numbered.steps),
			withExtras,
		]
		writeFileSync(join(GUIDES_OUT, `${g.slug}.md`), lines.join('\n'))
	})
}

// ---------- Skills ----------

function frontmatter(text) {
	const m = text.replace(/^\uFEFF/, '').match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?/)
	const out = {}
	for (const line of (m?.[1] ?? '').split(/\r?\n/)) {
		const kv = line.match(/^([A-Za-z0-9_-]+):\s*(.*)$/)
		if (kv) out[kv[1]] = kv[2].trim().replace(/^(["'])(.*)\1$/, '$2')
	}
	return { fm: out, body: m ? text.slice(m[0].length) : text }
}

function generateSkills() {
	rmSync(SKILLS_OUT, { recursive: true, force: true })
	mkdirSync(SKILLS_OUT, { recursive: true })
	SKILL_NAMES.forEach((name, i) => {
		const src = join(ROOT, 'skills', name, 'SKILL.md')
		if (!existsSync(src)) return
		const { fm, body } = frontmatter(read(src))
		const { body: rest } = stripH1(body.trimStart())
		const lines = [
			'---',
			`title: ${yaml(name)}`,
			`sidebar_position: ${i + 1}`,
			`description: ${yaml(fm.description ?? '')}`,
			`custom_edit_url: ${REPO}/edit/main/skills/${name}/SKILL.md`,
			'---',
			'',
			`# ${name}`,
			'',
			`<div class="vai-meta"><span class="vai-live">Shipped</span><span>Skill</span><span>From <code>skills/${name}/SKILL.md</code></span></div>`,
			'',
			fm.description ?? '',
			'',
			'```bash',
			`npx skills add rtorcato/video-ai --skill ${name}`,
			'```',
			'',
			rewriteLinks(rest, `skills/${name}/SKILL.md`, 'skills'),
		]
		writeFileSync(join(SKILLS_OUT, `${name}.md`), lines.join('\n'))
	})
}

// ---------- Styles ----------

// What the Styles table doesn't say: display name, the short look and font samples.
const STYLE_META = {
	default: {
		label: 'Default',
		short: 'Gradients, white cards, caption pills',
		useFor: 'Showcases and product tours',
		base: '',
		fonts: [],
	},
	ledger: {
		label: 'Ledger',
		short: 'Flat editorial',
		base: 'flat, typographic',
		fonts: [
			['Inter Tight', 800, 'headings'],
			['IBM Plex Mono', 500, 'labels and numbers'],
		],
	},
	prompt: {
		label: 'Prompt',
		short: 'Terminal-first',
		base: 'terminal-first',
		fonts: [['JetBrains Mono', 500, 'everything']],
	},
	walkthrough: {
		label: 'Walkthrough',
		short: 'Step-by-step how-to',
		base: 'step-by-step + phone',
		fonts: [
			['Manrope', 800, 'headings and captions'],
			['IBM Plex Mono', 500, 'labels'],
		],
	},
	gameshow: {
		label: 'Gameshow',
		short: 'Quiz-show explainer',
		base: 'question and reveal',
		fonts: [
			['Archivo', 900, 'headings, uppercase'],
			['JetBrains Mono', 500, 'kickers, clock and score'],
		],
	},
	orbit: {
		label: 'Orbit',
		short: 'Space mission control',
		base: 'seeded drifting background',
		fonts: [
			['Space Grotesk', 700, 'headings'],
			['Space Mono', 400, 'HUD labels'],
		],
	},
	market: {
		label: 'Market',
		short: 'Finance desk, three hosts',
		base: 'charts, tickers, hosts',
		fonts: [
			['IBM Plex Sans Condensed', 700, 'headlines'],
			['IBM Plex Mono', 700, 'every number'],
		],
	},
}
const ORDER = ['default', 'ledger', 'prompt', 'walkthrough', 'gameshow', 'orbit', 'market']

/** Rows of the Styles table in references/style.md, keyed by style. */
function styleTable() {
	const md = read(join(ROOT, 'skills/video-basic/references/style.md'))
	const rows = {}
	for (const line of md.split('\n')) {
		const m = line.match(/^\|\s*`([a-z-]+)`\s*\|(.*)\|\s*$/)
		if (!m) continue
		const [useFor, look, motion] = m[2].split('|').map((c) => c.trim())
		rows[m[1]] = { useFor, look, motion }
	}
	return rows
}

/** `body.dark{...}` / `body.light{...}` custom properties from a template. */
function tokens(html, theme) {
	const m = html.match(new RegExp(`body\\.${theme}\\s*\\{([^}]*)\\}`))
	if (!m) return []
	return [...m[1].matchAll(/--([A-Za-z0-9]+)\s*:\s*(#[0-9A-Fa-f]{3,8})/g)].map(([, n, v]) => [n, v])
}

/** Four swatches per theme: background, surface, ink and accent. */
function swatches(list) {
	if (!list.length) return []
	const get = (n) => list.find(([k]) => k === n)
	const acc = get('acc') ?? get('yel')
	return [list[0], list[1], get('ink'), acc].filter(Boolean)
}

/** Loop length of a GIF in seconds, from its Graphic Control Extension delays. */
function gifSeconds(file) {
	const b = readFileSync(file)
	let cs = 0
	for (let i = 0; i < b.length - 7; i++) {
		if (b[i] === 0x21 && b[i + 1] === 0xf9 && b[i + 2] === 0x04 && b[i + 7] === 0x00) {
			cs += b[i + 4] | (b[i + 5] << 8)
		}
	}
	return Math.max(1, Math.round(cs / 100))
}

const sentence = (s) => (s ? s[0].toUpperCase() + s.slice(1) : s)
/** "30–60s quizzes and myth-busters: one question per…" -> the part before the colon. */
const short = (s) => sentence((s ?? '').split(':')[0].trim())

function buildStyles() {
	const table = styleTable()
	const templates = join(ROOT, 'skills/video-basic/templates')
	return ORDER.filter((n) => n === 'default' || existsSync(join(templates, n, 'index.html'))).map(
		(name) => {
			const meta = STYLE_META[name]
			const row = table[name] ?? {}
			const html = read(join(templates, name === 'default' ? '' : name, 'index.html'))
			const gif = name === 'default' ? 'docs/preview.gif' : `docs/styles/${name}.gif`
			const lightGif = `docs/styles/${name}-light.gif`
			const hasVideo = name !== 'default'
			return {
				name,
				label: meta.label,
				short: meta.short,
				base: meta.base,
				useFor: meta.useFor ?? short(row.useFor),
				look: row.look ?? meta.short,
				motion: row.motion ?? '',
				fonts: meta.fonts.map(([family, weight, role]) => ({ family, weight, role })),
				dark: swatches(tokens(html, 'dark')),
				light: swatches(tokens(html, 'light')),
				gif: `img/gifs/${name}.gif`,
				gifLight: existsSync(join(ROOT, lightGif)) ? `img/gifs/${name}-light.gif` : null,
				seconds: existsSync(join(ROOT, gif)) ? gifSeconds(join(ROOT, gif)) : 0,
				poster: `img/styles/${name}-poster.png`,
				videoDark: hasVideo ? `${MEDIA}/${name}-dark.mp4` : null,
				videoLight: hasVideo ? `${MEDIA}/${name}-light.mp4` : null,
				src: { gif, lightGif },
			}
		}
	)
}

function stylePage(s, i) {
	const isDefault = s.name === 'default'
	const lead = isDefault
		? 'The look every video starts with: bright gradient backgrounds, white UI cards that spring in and highlighter caption pills.'
		: `${s.short}.`
	const lines = [
		'---',
		`title: ${yaml(s.label)}`,
		`sidebar_label: ${yaml(s.label)}`,
		`sidebar_position: ${i + 1}`,
		`sidebar_class_name: ${yaml(`vai-sw vai-sw--${s.name}`)}`,
		`description: ${yaml(`${s.label}: ${s.short}. For ${s.useFor.toLowerCase()}.`)}`,
		'custom_edit_url: null',
		'---',
		'',
		"import { StyleMeta, StylePreview, StyleSpec, StyleTokens, StyleFonts, OtherStyles } from '@site/src/components/StylePage'",
		'',
		`# ${s.label}`,
		'',
		`<StyleMeta name="${s.name}" />`,
		'',
		`<p className="vai-lead">${lead.replace(/[{}<>]/g, '')} For ${s.useFor.toLowerCase().replace(/[{}<>]/g, '')}.</p>`,
		'',
		'## Preview {#preview}',
		'',
		`<StylePreview name="${s.name}" />`,
		'',
		`<StyleSpec name="${s.name}" />`,
		'',
		'## Use it',
		'',
		'Ask for the style by name. The agent copies the template, writes your beats and renders.',
		'',
		'```text',
		isDefault
			? 'Make a 45-second explainer for this repo.'
			: `Make a 45-second explainer for this repo in the ${s.name} style, light theme.`,
		'```',
		'',
		'Or start from the template yourself:',
		'',
		'```sh',
		isDefault
			? 'mkdir ~/Movies/my-video && cp skills/video-basic/templates/index.html skills/video-basic/templates/beats.json ~/Movies/my-video/'
			: `cp -r skills/video-basic/templates/${s.name} ~/Movies/my-video`,
		'```',
		'',
	]
	if (isDefault) {
		lines.push(
			'## Tokens',
			'',
			'The default look takes its colours, gradient pairs and fonts from `brand.json`. Every field and its default is in [the style guide](https://github.com/rtorcato/video-ai/blob/main/skills/video-basic/references/style.md#brand).',
			'',
			'## Make it yours',
			'',
			'```json',
			'{ "colors": { "accent": "#22c55e" }, "backgrounds": ["#5b5cf0,#c26bd6"] }',
			'```',
			''
		)
	} else {
		const acc = s.dark.find(([k]) => k === 'acc' || k === 'yel')?.[0] ?? 'acc'
		lines.push(
			'## Tokens',
			'',
			'Every colour is a CSS variable. Override any of them per theme in `brand.json`.',
			'',
			`<StyleTokens name="${s.name}" />`,
			'',
			'### Fonts',
			'',
			`<StyleFonts name="${s.name}" />`,
			'',
			'## Make it yours',
			'',
			'```json',
			`{ "styles": { "${s.name}": { "dark": { "--${acc}": "#F59E0B" } } } }`,
			'```',
			''
		)
	}
	lines.push('## Other styles', '', `<OtherStyles name="${s.name}" />`, '')
	return lines.join('\n')
}

function generateStyles(styles) {
	mkdirSync(STYLES_OUT, { recursive: true })
	for (const f of readdirSync(STYLES_OUT)) {
		if (f !== 'index.mdx') rmSync(join(STYLES_OUT, f), { force: true })
	}
	styles.forEach((s, i) => {
		writeFileSync(join(STYLES_OUT, `${s.name}.mdx`), stylePage(s, i))
	})

	rmSync(GIFS_OUT, { recursive: true, force: true })
	mkdirSync(GIFS_OUT, { recursive: true })
	for (const s of styles) {
		if (existsSync(join(ROOT, s.src.gif)))
			cpSync(join(ROOT, s.src.gif), join(GIFS_OUT, `${s.name}.gif`))
		if (s.gifLight) cpSync(join(ROOT, s.src.lightGif), join(GIFS_OUT, `${s.name}-light.gif`))
	}

	mkdirSync(DATA_OUT, { recursive: true })
	const data = styles.map(({ src: _src, ...rest }) => rest)
	writeFileSync(join(DATA_OUT, 'styles.json'), `${JSON.stringify(data, null, '\t')}\n`)
}

function copyFonts() {
	const src = join(ROOT, 'skills/video-basic/scripts/fonts')
	rmSync(FONTS_OUT, { recursive: true, force: true })
	if (existsSync(src)) cpSync(src, FONTS_OUT, { recursive: true })
}

export function generate() {
	const styles = buildStyles()
	generateGuides(styles)
	generateSkills()
	generateStyles(styles)
	copyFonts()
	return { guides: GUIDES.length, skills: SKILL_NAMES.length, styles: styles.length }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
	const n = generate()
	console.log(`generate-pages: ${n.guides} guides, ${n.skills} skills, ${n.styles} styles`)
}
