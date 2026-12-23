# Getting into the HACS default list

Today the integration is installed as a *custom repository* in HACS. To have it listed in HACS without that
step, it has to be added to [hacs/default](https://github.com/hacs/default). The requirements are in the
[HACS publishing docs](https://hacs.xyz/docs/publish/include/).

## What the repository already meets

| Requirement | Where |
| --- | --- |
| Public GitHub repository with description, topics and issues | repository settings |
| OSI license recognised by GitHub | `LICENSE` (MIT) |
| `hacs.json` with a `name` | `hacs.json` |
| Valid `manifest.json`, passes Hassfest | CI job `hassfest` |
| Passes the HACS Action **without ignores** | CI job `hacs` |
| Brand icon | `custom_components/nspanel_easy/brand/icon.png` |
| Full GitHub releases (not only tags) | `.github/workflows/release.yml` |
| Domain `nspanel_easy` is not a core integration | – |

## What the owner has to do

The pull request must come from the owner's personal GitHub account, so these steps are manual:

1. Check that the latest CI run on `main` is green, including the `hacs` and `hassfest` jobs, and that a
   release was made after it.
2. Fork [hacs/default](https://github.com/hacs/default) and create a branch from `master`.
3. Add this line to the file `integration`, in alphabetical order (not at the end):

   ```
   wizzard722/nspanel-control
   ```

4. Open the pull request and fill in the whole template (an incomplete template is closed). Link a green
   HACS Action run and a green Hassfest run of this repository.
5. Wait for the review; this can take a long time. After the merge the integration shows up in HACS at the
   next scan.

Keep the repository public, unarchived and with working releases while the pull request is open.
