import useDocusaurusContext from '@docusaurus/useDocusaurusContext'
import { useEffect, useState } from 'react'

/** One style, as written to .generated/styles.json by scripts/generate-pages.mjs. */
export type Style = {
	name: string
	label: string
	short: string
	base: string
	useFor: string
	look: string
	motion: string
	fonts: Array<{ family: string; weight: number; role: string }>
	dark: Array<[string, string]>
	light: Array<[string, string]>
	/** Overlay styles (A, B, C) draw over real footage: no template, GIF or full video. */
	overlay: boolean
	/** Palette swatches of an overlay style (one theme). Empty for template styles. */
	palette: Array<[string, string]>
	gif: string | null
	gifLight: string | null
	seconds: number
	poster: string
	videoDark: string | null
	videoLight: string | null
}

export function useStyles(): Style[] {
	const { siteConfig } = useDocusaurusContext()
	return (siteConfig.customFields?.styles as Style[] | undefined) ?? []
}

export function useStyle(name: string): Style | undefined {
	return useStyles().find((s) => s.name === name)
}

/** True when the visitor asks for reduced motion. False during SSR. */
export function useReducedMotion(): boolean {
	const [reduced, setReduced] = useState(false)
	useEffect(() => {
		const mq = window.matchMedia('(prefers-reduced-motion: reduce)')
		setReduced(mq.matches)
		const on = (e: MediaQueryListEvent): void => setReduced(e.matches)
		mq.addEventListener('change', on)
		return () => mq.removeEventListener('change', on)
	}, [])
	return reduced
}
