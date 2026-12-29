# Set up your profile README

1. On GitHub, create a **public** repository named exactly like your login, for example `your-username/your-username`. If that profile repository already exists, add these files to it rather than replacing its history. The workflow runs automatically once you push it to the profile repo’s default branch.
2. Edit `config.json`: set your actual login, display name, subtitle, city, five or six milestones, technology list, and social links. Leave an optional social link empty to hide it; an empty `github` link uses the configured login. Technology `icon` values are the filenames (without `.svg`) in `assets/icons/`.
3. The header avatar is generated from `assets/farhan.webp`. Replace that file with your own photo (PNG, JPEG, or WebP, keeping the filename) to use a different portrait. A centered face with good contrast works best; the generator crops it to a square. Commit the photo so the workflow can read it. Without a readable photo at that path, the banner uses a geometric pixel avatar.
4. Preview locally:

   ```sh
   python -m pip install -r requirements.txt
   python scripts/generate.py --demo
   ```

   The command updates `README.md` and `dist/` with deterministic sample data. `--config`, `--username`, and `--avatar` can override the default inputs. Open an SVG directly in a browser to preview its animation. For a live local run, set `GITHUB_TOKEN` in your shell and run `python scripts/generate.py` without `--demo`.

5. Commit and push the files (including `.github/workflows/update-readme.yml`, `dist/`, and your optional photo) to the default branch. For a brand-new empty remote:

   ```sh
   git init -b main
   git add .
   git commit -m "Set up profile README"
   git remote add origin https://github.com/<username>/<username>.git
   git push -u origin main
   ```

   Replace both `<username>` placeholders. If you already cloned the profile repository, use its existing `origin` and default branch.

6. Open **Actions → Update profile README → Run workflow** on the default branch. GitHub also schedules it daily at midnight UTC. The workflow requests `contents: write` for committing changed files. If GitHub declines authenticated API reads with its built-in token, add a read-only token with access to the relevant public data as **Settings → Secrets and variables → Actions → New repository secret → `PROFILE_TOKEN`**. Keep the token out of `config.json` and source control. The workflow uses the built-in token for Git pushes, even with `PROFILE_TOKEN` set for API reads.

## What the numbers cover

- **Commits, PRs, and issues:** GitHub contribution totals for the displayed 365-day window, subject to GitHub's contribution rules and the token’s visibility. The heatmap and total also include other activity GitHub counts as contributions.
- **Stars and repos:** Current stars received and count of public repositories you own, including public forks. **Languages:** Share of GitHub-reported language bytes across public, owned non-fork repositories, with smaller entries grouped under **Other** when necessary.
- **Streaks:** Consecutive calendar days with at least one contribution in the displayed window. An active run ending yesterday still counts while today is in progress. Both streaks are bounded by the displayed dates.
- **Projects:** Up to four public pins in GitHub pin order, with links beneath the graphic. Manage them from **Customize your pins** on your profile.

Brand icons are vendored from [Simple Icons](https://simpleicons.org/) v14.0.0 (LinkedIn from v13.0.0); see [the catalog license](assets/icons/LICENSE.md). Brand marks remain subject to their owners’ terms.
