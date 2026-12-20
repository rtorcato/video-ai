import Link from '@docusaurus/Link'
import useBaseUrl from '@docusaurus/useBaseUrl'
import { type ReactElement, useState } from 'react'
import { useReducedMotion, useStyle, useStyles } from './styles'

type Props = { name: string }

/** Chips under the title. */
export function StyleMeta({ name }: Props): ReactElement | null {
	const s = useStyle(name)
	if (!s) return null
	return (
		<div className="vai-meta">
			<span className="vai-live">Shipped</span>
			{s.overlay ? (
				<>
					<span>Overlay style</span>
					<span>real footage</span>
				</>
			) : (
				<>
					<span>video-basic template</span>
					{s.name === 'default' ? null : <span>dark + light</span>}
					<span>brand.json</span>
				</>
			)}
		</div>
	)
}

/**
 * The preview stage: the style's GIF loop, a Dark/Light switch (when a light GIF
 * exists), a pause button and the full MP4. Paused on the poster under reduced motion.
 */
export function StylePreview({ name }: Props): ReactElement | null {
	const s = useStyle(name)
	const reduced = useReducedMotion()
	const [theme, setTheme] = useState<'dark' | 'light'>('dark')
	const [paused, setPaused] = useState(false)
	const poster = useBaseUrl(s ? `/${s.poster}` : '/')
	const gifDark = useBaseUrl(s ? `/${s.gif}` : '/')
	const gifLight = useBaseUrl(s?.gifLight ? `/${s.gifLight}` : '/')
	if (!s) return null
	if (s.overlay) {
		return (
			<figure className="vai-stage">
				<img src={poster} alt={`${s.label} overlay style, caption card`} width={640} height={360} />
				<figcaption className="vai-stage__bar">
					<span>Still from the sample beats, on a placeholder scene</span>
				</figcaption>
			</figure>
		)
	}
	const still = reduced || paused
	const gif = theme === 'light' && s.gifLight ? gifLight : gifDark
	const video = theme === 'light' ? s.videoLight : s.videoDark
	return (
		<figure className="vai-stage">
			<img
				src={still ? poster : gif}
				alt={`${s.label} style, ${still ? 'still' : `${theme} theme, looping preview`}`}
				width={640}
				height={360}
			/>
			<figcaption className="vai-stage__bar">
				{s.gifLight ? (
					<span className="vai-seg">
						{(['dark', 'light'] as const).map((t) => (
							<button
								key={t}
								type="button"
								aria-pressed={theme === t}
								className={theme === t ? 'vai-seg__on' : undefined}
								onClick={() => setTheme(t)}
							>
								{t === 'dark' ? 'Dark' : 'Light'}
							</button>
						))}
					</span>
				) : null}
				<span>
					{s.seconds ? `${s.seconds}s loop of the sample beats` : 'Loop of the sample beats'}
				</span>
				{reduced ? null : (
					<button type="button" className="vai-stage__pause" onClick={() => setPaused(!paused)}>
						{paused ? 'Play' : 'Pause'}
					</button>
				)}
				<span className="vai-stage__sp" />
				{video ? <a href={video}>▶ Full video ({theme}) ↗</a> : null}
			</figcaption>
		</figure>
	)
}

/** Use it for / Look / Motion, from the Styles table in references/style.md. */
export function StyleSpec({ name }: Props): ReactElement | null {
	const s = useStyle(name)
	if (!s) return null
	return (
		<div className="vai-spec">
			<div>
				<i>Use it for</i>
				{s.useFor}
			</div>
			<div>
				<i>Look</i>
				{s.look}
			</div>
			{s.motion ? (
				<div>
					<i>Motion</i>
					{s.motion}
				</div>
			) : null}
		</div>
	)
}

/** Background, surface, ink and accent swatches for each theme, from the template. */
export function StyleTokens({ name }: Props): ReactElement | null {
	const s = useStyle(name)
	if (!s) return null
	if (s.overlay) {
		return (
			<div className="vai-tok">
				<div className="vai-tok__theme">
					<b>Palette</b>
					<div className="vai-sws">
						{s.palette.map(([token, hex]) => (
							<div key={token}>
								<span style={{ background: hex }} />
								{token} <code>{hex}</code>
							</div>
						))}
					</div>
				</div>
			</div>
		)
	}
	return (
		<div className="vai-tok">
			{(['dark', 'light'] as const).map((theme) => (
				<div key={theme} className="vai-tok__theme">
					<b>{theme === 'dark' ? 'Dark' : 'Light'}</b>
					<div className="vai-sws">
						{s[theme].map(([token, hex]) => (
							<div key={token}>
								<span style={{ background: hex }} />
								<code>--{token}</code> {hex}
							</div>
						))}
					</div>
				</div>
			))}
		</div>
	)
}

/** A sample of each family, set in the vendored font. */
export function StyleFonts({ name }: Props): ReactElement | null {
	const s = useStyle(name)
	if (!s?.fonts.length) return null
	return (
		<div className="vai-fonts">
			{s.fonts.map((f) => (
				<div key={f.family}>
					<div
						className="vai-fonts__sample"
						style={{
							fontFamily: `"${f.family}", var(--ifm-font-family-base)`,
							fontWeight: f.weight,
						}}
					>
						{f.family} {f.weight}
					</div>
					<small>{f.role}</small>
				</div>
			))}
		</div>
	)
}

/** Posters of every other style, linking to their pages. */
export function OtherStyles({ name }: Props): ReactElement {
	const others = useStyles().filter((s) => s.name !== name)
	const base = useBaseUrl('/')
	return (
		<div className="vai-others">
			{others.map((s) => (
				<Link key={s.name} to={`/styles/${s.name}`}>
					<img src={`${base}${s.poster}`} alt="" width={640} height={360} loading="lazy" />
					<span>{s.label}</span>
				</Link>
			))}
		</div>
	)
}
