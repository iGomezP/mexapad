# Releasing MexaPad

Maintainer notes. A release is a version tag: GitHub builds and publishes the rest.

## Branches

- `main` is what gets released. Nothing is committed to it directly.
- Work happens on `feat/*` or `fix/*` branches and reaches `main` through a pull request in Forgejo.
- QA is a check on a real controller before tagging, not a separate branch: there is no deployed environment to test a `dev` or `qa` branch on.

## How it flows

```
git tag v0.2.0 → push to Forgejo
Forgejo push mirror → GitHub (branches and tags; releases are not mirrored)
GitHub Actions (.github/workflows/release.yml) → tests → MexaPad.exe → installer → GitHub release
MexaPad on start → GitHub Releases API → "MexaPad 0.2.0 is available"
```

## Cut a release

1. Set the new version in `mexapad/__init__.py` (`__version__ = "0.2.0"`). It is the only place: `pyproject.toml` reads it.
2. Commit, then tag the same version with a `v`:

   ```powershell
   git tag v0.2.0
   git push origin main --tags
   ```

3. Wait for the **Release** workflow on GitHub. It stops if the tag and `__version__` differ, or if a test fails.
4. Check the release page: it holds `MexaPad-0.2.0-setup.exe` and `MexaPad-0.2.0-portable.zip`, with notes generated from the commits.

Running copies see the new version the next time they open.

## Build locally

```powershell
pip install -r requirements-build.txt
pyinstaller packaging/mexapad.spec --noconfirm
iscc /DAppVersion=0.2.0 packaging\mexapad.iss
```

The app folder lands in `dist\MexaPad`, the installer in `dist\`. `iscc` comes with [Inno Setup 6](https://jrsoftware.org/isinfo.php).

## Things that must stay in step

| What | Where | Why |
|---|---|---|
| `AppId` GUID | `packaging/mexapad.iss` | Windows finds the installed copy by it. Changing it installs a second copy instead of upgrading. |
| App user model ID `Zevaken.MexaPad` | `mexapad/resources.py` and the `[Icons]` entry of `mexapad.iss` | The Start menu shortcut carries it, so notifications show "MexaPad". A test checks both match. |
| `RELEASES_REPO` | `mexapad/updates.py` | The `owner/name` of the public GitHub repository. Empty turns the update check off. |

## Code signing (planned)

The installer is not signed yet, so Windows SmartScreen shows *"Windows protected your PC"* until enough people have run it. The plan is free signing from the [SignPath Foundation](https://signpath.org/), which signs open source projects built in a verifiable way (here, GitHub Actions). Signing does not remove the warning at once: it lets the reputation build on the certificate instead of on each new file.

Their [conditions](https://signpath.org/terms), checked on 10 December 2026:

| Condition | Status |
|---|---|
| OSI license, no proprietary parts | Met: MIT; dependencies are open source (`hidapi` BSD/GPL-3, Python, PyInstaller) |
| Already released in the form to sign | Met: v0.1.0 setup.exe and portable zip |
| Functionality described on the download page | Met: README |
| Uninstallation provided | Met: Inno Setup uninstaller |
| No system changes without warning | Met: per-user install, no admin rights |
| Built from source in a verifiable way | Met: tag-triggered GitHub Actions workflow |
| Data sent to other systems disclosed and can be turned off | Met: [Privacy](../README.md#privacy) and **Check for updates** |
| Metadata on every signed binary: same product name and version | **To do:** `MexaPad.exe` has no version resource; add one from `__version__` in the PyInstaller spec, and `VersionInfoVersion` in `mexapad.iss` |
| MFA for everyone on SignPath and the source repository | **To check:** GitHub and Forgejo accounts |
| Roles: authors, reviewers, approvers; every signing request approved | **To do:** name them (today one maintainer holds all three) |
| Code signing policy on the project's home page, with the SignPath attribution | **To do** once accepted: a "Code signing policy" section in the README |

Then: apply on signpath.org, add the SignPath GitHub Action to `release.yml` between "Build the installer" and the release step, and sign both `MexaPad.exe` (before Inno Setup packs it) and the setup.exe.
