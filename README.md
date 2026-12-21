# lovepoteto
A fan-maintained encyclopedia of Lauren Tan’s work in English, Chinese, and Japanese.

## Hourly updates

[Archive clock](https://github.com/Do-fei/lovepoteto/actions/workflows/clock.yml) requests a scan each UTC hour on standard GitHub-hosted Linux runners. The first opportunity is minute 13, with retries at minutes 33 and 53. GitHub [can delay or drop scheduled events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) and disables schedules after 60 days of repository inactivity in public repositories. No Mac, user session, custom secrets or paid API are required.

- The clock runs serially. It checks successful native schedule and GitHub Actions bot runs on main created since the current UTC hour began. Only a successful `archive / scan` in a successful run counts. A skipped scan, a human-triggered run or a failed check leaves the next slot open. An outage across all slots can still leave an hour uncovered. The next scan checks the full lookback window.
- [Archive backup timer](https://github.com/Do-fei/lovepoteto/actions/workflows/timer.yml) provides a second trigger when GitHub misses cron events. It waits on the dedicated `archive-interval` environment's [29-minute wait timer](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments#wait-timer) without occupying a runner or creating a deployment. Each wake queues one successor and asks the same clock to check if work is due. Two opportunities per hour leave room for runner delays. A missing or too-short delay, a rerun or 60 days without a push stops the chain. Neither trigger can guarantee service during GitHub outages.
- To verify cadence, check **Archive clock** for **schedule** or **workflow_dispatch** by **github-actions[bot]**, then inspect the start time and result of **archive / scan**. A green clock with only **due** means the scan already ran. Its summary links to the earlier run. Starting **Archive clock** yourself tests the check and collects only if due, with publishing disabled.
- Normally one backup timer is waiting. To restart a stopped timer, check that the wait rule is set to 29 minutes, then run **Archive backup timer** once on main. To pause, disable both **Archive backup timer** and **Archive clock** and cancel any waiting timer.
- Manual runs of [Hourly archive check](https://github.com/Do-fei/lovepoteto/actions/workflows/hourly.yml) on main perform a real check by default. Use **collect_only** to refresh the queue without running the model or publishing. Use **replay** separately to exercise a known long post, translations, review, cover and build without publishing.
- Each scan follows the public @poteto timeline and Articles pagination back 60 days, with a safety cap of 16 pages per feed and host. Pinned posts and quoted links cannot end a sweep early. Additional snapshots and RSS supplement discovery. These sources can share upstream data, lag, or miss posts. A failure to reach the cutoff, stale results or a missing previously archived ID is flagged in the Actions summary. Other verified entries can still publish.
- Coverage counts compare discovered links to **already known entries** in the window. They cannot measure posts missing from all indexes. The summary includes date ranges, candidates, source errors and outstanding reviews. FixTweet supplies text and account metadata. The updater checks the author ID, handle, status ID, date and completeness. It excludes replies and reposts, and considers Articles and standalone posts over 280 characters.
- YouTube uses a separate 30-day window with channel feeds and public searches. If a feed is unavailable, the channel’s public video titles provide additional leads. The same verification rules still apply.
- Video publication requires matching speaker evidence, a known channel in automation/sources.py, the original video metadata (watch page or matching official feed and YouTube search runtime) and at least three usable host timestamps. Viewing guides explicitly credit descriptions and chapters. Unknown channels, ambiguous appearances and missing metadata require review. Only add a channel ID after verifying the original publisher.
- A pinned Qwen3-4B-Instruct-2507 model runs via llama.cpp on the runner only for eligible material. A second pass with the same model can veto a draft. This automated review can make mistakes. Each run reviews up to three drafts, reserving one slot for the latest candidate. The remaining slots prioritize the oldest queued work.
- The Actions cache checkpoints public IDs and retry times **before** model startup. The next scan removes published IDs only after seeing them in the repository. Failed fetches retry on later checks, editorial vetoes after a day. Confirmed short posts and other X exclusions are rechecked after 24 hours. Pending leads can survive a disappearing index for up to 60 days on X or 30 days on YouTube from first discovery. Cache eviction can shorten that period. A cold start rescans the full window.
- The collector has read access only. A separate job accepts structured data, generates local covers from the site artwork, runs the static build, and pushes only validated changes without force. It dispatches [Publish LovePoteto](https://github.com/Do-fei/lovepoteto/actions/workflows/pages.yml) explicitly because bot pushes do not trigger ordinary push workflows. The next scan checks for an unpublished homepage. A partial scan can report failure while other verified entries still publish.

## Maintenance

Run from the repository root with Python 3.12 and Node.js 22 or newer.

```sh
python3 -m unittest discover -s automation
node build.mjs
git diff --check
```

Commit the JSON sources, covers and regenerated docs together. Pages must use GitHub Actions. The publish workflow checks reproducibility, deploys docs and compares the three live homepages and changed pages, styles and covers against the commit. To retry a deployment, manually run Publish LovePoteto on main. To stop automatic publication, pause both triggers as described above before reverting a bad content commit.
