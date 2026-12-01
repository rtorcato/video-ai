import { existsSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import type * as Preset from '@docusaurus/preset-classic'
import type { Config } from '@docusaurus/types'
import { GITHUB_PROFILE, footerCopyright, projectFamilyItems } from '@rtorcato/shared-docs'
import { themes as prismThemes } from 'prism-react-renderer'

const REPO = 'https://github.com/rtorcato/video-ai'

// Written by scripts/generate-pages.mjs from references/style.md and the templates,
// so the homepage and style pages move with the repo.
const STYLES_JSON = join(__dirname, '.generated/styles.json')
const styles = existsSync(STYLES_JSON) ? JSON.parse(readFileSync(STYLES_JSON, 'utf8')) : []

const config: Config = {
	title: 'video-ai',
	tagline: 'Explainer videos from HTML, rendered by your agent.',
	favicon: 'img/favicon.svg',

	url: 'https://docs.torcato.dev',
	baseUrl: '/video-ai/',

	organizationName: 'rtorcato',
	projectName: 'video-ai',

	customFields: { styles },

	onBrokenLinks: 'warn',

	markdown: {
		format: 'detect',
		hooks: {
			onBrokenMarkdownLinks: 'warn',
		},
	},

	i18n: {
		defaultLocale: 'en',
		locales: ['en'],
	},

	// The vendored OFL fonts, for the font samples on the style pages.
	stylesheets: [{ href: '/video-ai/fonts/fonts.css' }],

	presets: [
		[
			'classic',
			{
				// One docs instance at the site root: content/docs/* serves /docs/* (guides,
				// skills) and content/styles/* serves /styles/*, under one sidebar.
				docs: {
					path: 'content',
					sidebarPath: './sidebars.ts',
					routeBasePath: '/',
					editUrl: `${REPO}/edit/main/apps/docs/`,
				},
				blog: false,
				theme: {
					customCss: './src/css/custom.css',
				},
			} satisfies Preset.Options,
		],
	],

	plugins: [
		'@rtorcato/shared-docs/docusaurus',
		[
			'@easyops-cn/docusaurus-search-local',
			{
				hashed: true,
				indexDocs: true,
				indexBlog: false,
				docsRouteBasePath: '/',
				docsDir: 'content',
				highlightSearchTermsOnTargetPage: true,
				searchBarShortcutHint: false,
			},
		],
	],

	themeConfig: {
		colorMode: {
			defaultMode: 'dark',
			respectPrefersColorScheme: true,
		},
		image: 'img/social-card.png',
		// No npm link: video-ai isn't on npm.
		navbar: {
			title: 'video-ai',
			logo: {
				alt: 'video-ai',
				src: 'img/favicon.svg',
				width: 26,
				height: 26,
			},
			items: [
				{
					to: '/docs',
					position: 'left',
					label: 'Docs',
					activeBaseRegex: '^/video-ai/docs(?!/skills)',
				},
				{ to: '/styles', position: 'left', label: 'Styles', activeBaseRegex: '^/video-ai/styles' },
				{
					to: '/docs/skills/video-basic',
					position: 'left',
					label: 'Skills',
					activeBaseRegex: '^/video-ai/docs/skills',
				},
				{
					type: 'dropdown',
					label: 'Projects',
					position: 'left',
					items: [...projectFamilyItems(), { label: 'All on GitHub →', href: GITHUB_PROFILE }],
				},
				{ href: REPO, label: 'GitHub', position: 'right' },
			],
		},
		footer: {
			style: 'dark',
			links: [
				{
					title: 'Documentation',
					items: [
						{ label: 'Getting started', to: '/docs' },
						{ label: 'Install', to: '/docs/install' },
						{ label: 'Styles', to: '/styles' },
						{ label: 'Adding a style', to: '/docs/guides/adding-a-style' },
					],
				},
				{
					title: 'Resources',
					items: [
						{ label: 'GitHub', href: REPO },
						{ label: 'Changelog', href: `${REPO}/blob/main/CHANGELOG.md` },
						{ label: 'Examples', href: `${REPO}/tree/main/examples` },
					],
				},
				{ title: 'Projects', items: projectFamilyItems() },
				{
					title: 'Community',
					items: [
						{ label: '@rtorcato', href: GITHUB_PROFILE },
						{ label: 'Issues', href: `${REPO}/issues` },
						{ label: 'License (MIT)', href: `${REPO}/blob/main/LICENSE` },
					],
				},
			],
			copyright: footerCopyright(),
		},
		// `theme` is the LIGHT-mode Prism theme and `darkTheme` the dark one; the
		// shared stylesheet assumes this pairing.
		prism: {
			theme: prismThemes.vsLight,
			darkTheme: prismThemes.vsDark,
			additionalLanguages: ['bash', 'json'],
		},
	} satisfies Preset.ThemeConfig,
}

export default config
