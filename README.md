# lovepoteto
A fan-maintained encyclopedia of Lauren Tan’s work in English, Chinese, and Japanese.

## Hourly updates

[Hourly archive check](https://github.com/Do-fei/lovepoteto/actions/workflows/hourly.yml) runs on the public repository's standard GitHub-hosted Linux runners at minute 17 each hour. GitHub can delay jobs or suspend schedules on inactive public repositories. No Mac, user session, custom secrets or paid API are required.

- The run summary lists source coverage, held links and accepted entries. Manual runs on main perform a real check by default. Enable **replay** to exercise a known long post, translations, review, cover and build in a disposable checkout without publishing.
- Discovery checks the public timeline and Articles indexes for @poteto, public YouTube searches and channel feeds. The 30-day cutoff applies to discovered links. These sources are not exhaustive or guaranteed available. A public index may lag or show only its first page. FixTweet supplies post text and account metadata. The updater checks the author ID, handle, status ID, date and completeness. It excludes replies and reposts, and considers Articles and standalone posts over 280 characters.
- Video publication requires matching speaker evidence, a known channel in automation/sources.py, the original video metadata (watch page or matching official feed and YouTube search runtime) and at least three usable host timestamps. Viewing guides explicitly credit descriptions and chapters. Unknown channels, ambiguous appearances and missing metadata require review. Only add a channel ID after verifying the original publisher.
- A pinned Qwen3-4B-Instruct-2507 model runs via llama.cpp on the runner only for eligible material. A second pass with the same model can veto a draft. This automated review can make mistakes. Each run considers at most three drafts. Failed fetches retry on later checks, editorial vetoes after a day. The disposable Actions cache tracks pending public IDs and retry times for up to 30 days. Rejected items never go into the site.
- The collector has read access only. A separate job accepts structured data, generates local covers from the site artwork, runs the static build, and pushes only validated changes without force. It dispatches [Publish LovePoteto](https://github.com/Do-fei/lovepoteto/actions/workflows/pages.yml) explicitly because bot pushes do not trigger ordinary push workflows. The next scan checks for an unpublished homepage. A partial scan can report failure while other verified entries still publish.

## Maintenance

Run from the repository root with Python 3.12 and Node.js 22 or newer.

```sh
python3 -m unittest discover -s automation
node build.mjs
git diff --check
```

Commit the JSON sources, covers and regenerated docs together. Pages must use GitHub Actions. The publish workflow checks reproducibility, deploys docs and compares the three live homepages and changed pages, styles and covers against the commit. To retry a deployment, manually run Publish LovePoteto on main. To stop automatic publication, disable Hourly archive check before reverting a bad content commit.
