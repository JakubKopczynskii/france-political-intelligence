# Publishing the public site (prepared, not enabled)

Nothing here runs until the repository owner enables it.

## What it does

`update-and-deploy.yml` runs on weekday mornings (and on demand):

1. Runs `python -m meridian.publish`: downloads public data, runs the models, appends forecast snapshots, resolves due forecasts and writes `frontend/public/data/`.
2. Checks the forecast registry is still valid and append-only, runs the tests and the secret scan. Any failure stops the run before anything is committed.
3. Commits `forecasts/` and `frontend/public/data/` to the branch it ran on.
4. Builds the static site and deploys it to GitHub Pages.

## Cost

£0. The repository is public, and GitHub Actions minutes and GitHub Pages hosting are free for public repositories. No secrets or API keys are needed. If the repository is ever made private, Actions minutes become metered beyond the free allowance: check before doing that.

## To enable

1. Merge the feature branch into `main` (owner approval).
2. Copy `docs/deploy/update-and-deploy.yml` to `.github/workflows/update-and-deploy.yml`.
3. Repository Settings → Pages → Source: **GitHub Actions**.
4. Run the workflow once by hand (Actions → Update data and deploy site → Run workflow) and check the site at `https://<owner>.github.io/<repo>/`.

## Known limitations of the scheduled run

- The France module's SQLite database is rebuilt from scratch on each run, so its blended-probability history only covers the current run. Its polls, prices and episodes are re-fetched each time.
- Reddit and Google Trends (minor France sentiment signals) may be blocked from GitHub's runners; the module falls back without them.
- Downloads are cached between runs (`data/http_cache`); if the cache is evicted the run simply fetches everything again.
- Commits by the workflow go to the branch it ran on. If `main` is protected, give the workflow permission to push or switch it to opening a pull request.
