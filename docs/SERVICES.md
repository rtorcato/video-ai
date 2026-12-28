# Outside services

What this project uses, and what you need of your own to use it.

| Service | What it is for | Limits and terms | Paid |
|---|---|---|---|
| GitHub Actions | CI and the docs deploy | [GitHub's terms](https://docs.github.com/en/site-policy) | No: the repository is public |
| Cloudflare Workers | Hosts the [docs site](https://docs.torcato.dev/video-ai/) | [Cloudflare's terms](https://www.cloudflare.com/terms/) | Free |
| Higgsfield | Optional. The `video-generate` skill calls its CLI with the **user's own** account to make a clip or a still | Credits [expire each billing cycle](https://higgsfield.ai/pricing.md); uploads and results may be used to train its models ([terms](https://higgsfield.ai/terms-of-use-agreement), 18 or older) | Yes, by the user who chooses it. The project pays nothing and CI never calls it. Approved as optional support by the owner on 28 December 2026 ([plan](https://github.com/rtorcato/video-ai/issues/153#issuecomment-8155345345)) |

The skills render on your machine. Apart from `video-generate`, none of them needs an account. Optional hosted voices in `video-voice` run only if you pass your own command.
