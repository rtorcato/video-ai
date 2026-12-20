import Link from '@docusaurus/Link'
import useBaseUrl from '@docusaurus/useBaseUrl'
import { type ReactElement, useState } from 'react'
import { type Style, useReducedMotion, useStyles } from './styles'

/**
 * A style card: a poster still that plays the dark GIF on hover or keyboard focus.
 * Only the hovered card animates (six loops at once is heavy), and under reduced
 * motion the poster stays put.
 */
export function StyleCard({ style }: { style: Style }): ReactElement {
	const reduced = useReducedMotion()
	const [active, setActive] = useState(false)
	const poster = useBaseUrl(`/${style.poster}`)
	const gif = useBaseUrl(`/${style.gif ?? style.poster}`)
	const playing = active && !reduced && style.gif !== null
	const on = (): void => setActive(true)
	const off = (): void => setActive(false)
	return (
		<article
			className="vai-card"
			onMouseEnter={on}
			onMouseLeave={off}
			onFocus={on}
			onBlur={(e) => {
				if (!e.currentTarget.contains(e.relatedTarget as Node | null)) off()
			}}
		>
			<img
				className="vai-card__media"
				src={playing ? gif : poster}
				alt={`${style.label} style preview`}
				width={640}
				height={360}
				loading="lazy"
			/>
			<div className="vai-card__body">
				<div className="vai-card__top">
					<h3 className="vai-card__name">
						<Link className="vai-card__link" to={`/styles/${style.name}`}>
							{style.label}
						</Link>
					</h3>
					<span className="vai-card__kind">{style.short}</span>
				</div>
				<p>{style.useFor}</p>
				<div className="vai-card__foot">
					{style.overlay ? (
						<span>Overlay for real footage</span>
					) : style.videoDark && style.videoLight ? (
						<span className="vai-card__videos">
							Full video: <a href={style.videoDark}>dark</a> · <a href={style.videoLight}>light</a>
						</span>
					) : (
						<span>Gradient look</span>
					)}
					<span aria-hidden="true" className="vai-card__more">
						Details →
					</span>
				</div>
			</div>
		</article>
	)
}

/**
 * The styles grid. The homepage leaves out Default (it's in the hero) and the overlay
 * styles; /styles shows the template styles, and `overlay` shows the overlay ones.
 */
export function StyleGrid({
	all = false,
	overlay = false,
}: {
	all?: boolean
	overlay?: boolean
}): ReactElement {
	const styles = useStyles().filter((s) => s.overlay === overlay && (all || s.name !== 'default'))
	return (
		<div className="vai-grid">
			{styles.map((s) => (
				<StyleCard key={s.name} style={s} />
			))}
		</div>
	)
}
