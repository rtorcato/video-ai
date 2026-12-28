import Link from '@docusaurus/Link'
import useBaseUrl from '@docusaurus/useBaseUrl'
import CommandBlock from '@rtorcato/shared-docs/components/CommandBlock'
import Siblings from '@rtorcato/shared-docs/components/Siblings'
import Layout from '@theme/Layout'
import { type ReactElement, useState } from 'react'
import { StyleGrid } from '../components/StyleCard'
import { useReducedMotion, useStyle } from '../components/styles'
import styles from './index.module.css'

const STEPS = [
	[
		'Beats',
		"The agent reads your README, docs and brand/ and writes one idea per scene, with the line you'll say.",
	],
	['One page', 'A single HTML page whose render(t) draws any moment as a pure function of time.'],
	['Film it', 'Playwright steps the page frame by frame and pipes it into ffmpeg.'],
	['Ship', 'An MP4, or an editable timeline for Resolve or CapCut with every cut in place.'],
]

const SKILLS = [
	['video-basic', 'One finished MP4 from a single HTML page.', 'edit the HTML, re-render'],
	[
		'video-pro',
		'A layered timeline for DaVinci Resolve or CapCut: camera, graphics and caption tracks.',
		'needs DaVinci Resolve (free) or CapCut',
	],
	[
		'video-capture',
		'Film the real web UI and terminal output as clips a card can show.',
		'Playwright · ffmpeg',
	],
	[
		'video-voice',
		'Narration with beats retimed to the spoken words and ducked music.',
		'local voice or your own take',
	],
	[
		'video-generate',
		'Optional: a clip or still from your Higgsfield credits, after you say yes to the price.',
		'your Higgsfield account',
	],
]

/** The clapperboard mark from brand/favicon.svg, drawn in the accent. */
const Mark = ({ size }: { size: number }): ReactElement => (
	<svg className={styles.mark} width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
		<rect width="32" height="32" rx="8" fill="var(--jt-accent)" />
		<svg
			aria-hidden="true"
			x="6.72"
			y="6.72"
			width="18.56"
			height="18.56"
			viewBox="0 0 24 24"
			fill="none"
			stroke="var(--jt-on-accent)"
			strokeWidth="2.2"
			strokeLinecap="round"
			strokeLinejoin="round"
		>
			<path d="M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3Z" />
			<path d="m6.2 5.3 3.1 3.9" />
			<path d="m12.4 3.4 3.1 4" />
			<path d="M3 11h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" />
		</svg>
	</svg>
)

/** The hero player: the default style's loop, paused on its poster under reduced motion. */
function Player(): ReactElement {
	const s = useStyle('default')
	const reduced = useReducedMotion()
	const [paused, setPaused] = useState(false)
	const gif = useBaseUrl(s ? `/${s.gif}` : '/')
	const poster = useBaseUrl(s ? `/${s.poster}` : '/')
	const still = reduced || paused
	return (
		<figure className={styles.player}>
			<img
				src={still ? poster : gif}
				alt="A window beat from the torcato.dev showcase, in the default style"
				width={720}
				height={405}
			/>
			<figcaption className={styles.playerBar}>
				<span>
					<b>torcato.dev showcase</b> · default style
				</span>
				{reduced ? (
					<span className={styles.loop}>{s?.seconds ? `${s.seconds}s loop` : 'loop'}</span>
				) : (
					<button type="button" className={styles.loop} onClick={() => setPaused(!paused)}>
						{paused ? '▶ Play' : `❚❚ ${s?.seconds ? `${s.seconds}s loop` : 'Pause'}`}
					</button>
				)}
			</figcaption>
		</figure>
	)
}

export default function Home(): ReactElement {
	return (
		<Layout title="video-ai" description="Explainer videos from HTML, rendered by your agent.">
			<header className={styles.hero}>
				<div className={styles.heroInner}>
					<Mark size={56} />
					<h1 className={styles.wordmark}>
						video-<span>ai</span>
					</h1>
					<p className={styles.tagline}>Explainer videos from HTML, rendered by your agent.</p>
					<p className={styles.tagline2}>
						Agent skills for Claude and any agent that reads SKILL.md.
					</p>
					<div className={styles.heroGrid}>
						<Player />
						<figure className={styles.pipe}>
							<div className={styles.pipeHead}>
								<span>how a video gets made</span>
								<span className={styles.mono}>4 steps · runs locally</span>
							</div>
							<ol>
								{STEPS.map(([title, text], i) => (
									<li key={title}>
										<span className={styles.n}>0{i + 1}</span>
										<div>
											<b>{title}</b>
											<p>{text}</p>
										</div>
									</li>
								))}
							</ol>
						</figure>
					</div>
					<ul className={styles.no}>
						<li>No Remotion license</li>
						<li>No Adobe</li>
						<li>No paid AI video credits</li>
					</ul>
					<div className={styles.actions}>
						<div className={styles.buttons}>
							<Link className="button button--primary button--lg" to="/docs">
								Get started →
							</Link>
							<Link className="button button--secondary button--outline button--lg" to="/styles">
								Browse styles
							</Link>
						</div>
						<CommandBlock commands={['npx skills add rtorcato/video-ai']} />
						<p className={styles.req}>
							<span>Needs Python 3 + Playwright and ffmpeg.</span>
							<span>video-pro also needs DaVinci Resolve (free) or CapCut.</span>
						</p>
						<div className={styles.cli}>
							<p className={styles.or}>or use the CLI</p>
							<CommandBlock
								commands={[
									'uv tool install git+https://github.com/rtorcato/video-ai',
									'video-ai doctor',
								]}
							/>
							<p className={styles.cliNote}>
								Optional. <code>doctor</code> checks your machine before a render.{' '}
								<Link to="/docs/cli">CLI docs →</Link>
							</p>
						</div>
					</div>
				</div>
			</header>

			<main>
				<section className={styles.section}>
					<div className={styles.head}>
						<div>
							<h2 className={styles.h2}>Styles</h2>
							<p className={styles.sub}>
								Pick a look per video. Each ships dark and light themes and reads your brand.json.
							</p>
						</div>
						<Link className={styles.more} to="/styles">
							All styles →
						</Link>
					</div>
					<StyleGrid />
				</section>

				<section className={styles.section}>
					<div className={styles.head}>
						<div>
							<h2 className={styles.h2}>Skills</h2>
							<p className={styles.sub}>Five skills, each a folder you can copy on its own.</p>
						</div>
						<Link className={styles.more} to="/docs/install">
							Install →
						</Link>
					</div>
					<div className={styles.skills}>
						{SKILLS.map(([name, text, meta]) => (
							<Link key={name} className={styles.skill} to={`/docs/skills/${name}`}>
								<span className={styles.skillName}>
									{name}
									<span className={styles.chip}>Shipped</span>
								</span>
								<p>{text}</p>
								<span className={styles.skillMeta}>
									<span>{meta}</span>
									<span>Docs →</span>
								</span>
							</Link>
						))}
					</div>
				</section>

				<section className={styles.section}>
					<div className={styles.head}>
						<div>
							<h2 className={styles.h2}>Edit your video</h2>
							<p className={styles.sub}>
								Two skills, two ways to change a video after the first render.
							</p>
						</div>
					</div>
					<div className={styles.paths}>
						<div className={styles.path}>
							<span className={styles.lbl}>video-basic</span>
							<h3>Edit the page, re-render</h3>
							<p>The MP4 can't be opened back up, so every change goes into the HTML.</p>
							<ul>
								<li>Ask for a change in plain words</li>
								<li>Text and timing are cheap; a new layout is a rebuild</li>
							</ul>
							<Link to="/docs/guides/editing-basic">Editing a video-basic video →</Link>
						</div>
						<div className={styles.path}>
							<span className={styles.lbl}>video-pro</span>
							<h3>Edit the timeline in Resolve or CapCut</h3>
							<p>Import the FCPXML, swap your recording in for the placeholder and cut as usual.</p>
							<ul>
								<li>Fusion title templates (Resolve only) keep text editable</li>
								<li>Final Cut Pro is untested</li>
							</ul>
							<Link to="/docs/guides/choose-your-editor">Choose your editor →</Link>
						</div>
					</div>
				</section>
			</main>
			<Siblings self="@rtorcato/video-ai" />
		</Layout>
	)
}
