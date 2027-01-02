# Contributing to Narthex

Thank you for helping. Bug reports, ideas, documentation and code are all welcome.

By taking part you agree to the [Code of Conduct](CODE_OF_CONDUCT.md).

## Reporting a bug

Open a [Narthex issue](https://github.com/Enoa-devteam/Narthex/issues/new/choose). Include the following details.

- what you did, what you expected and what happened instead
- the commit from `git rev-parse HEAD` and how you run it
- relevant log excerpts with secrets, personal paths and chat content removed

A security problem is not a bug report: see [SECURITY.md](SECURITY.md).

## Suggesting a feature

Open an issue describing the problem it solves before writing much code, so that we can
agree on the shape of it first.

## Setting up

You need [uv](https://docs.astral.sh/uv/) and Node.js 24.

```sh
git clone https://github.com/Enoa-devteam/Narthex.git
cd Narthex
uv sync --frozen
(cd web && npm ci && npm run build)
KIWIX_DATA_DIR=./zims KIWIX_STATE_DIR=./state uv run zim-pro    # http://localhost:8080
```

For the web app with hot reload, run `npm run dev` in `web/` alongside the server.

Use a disposable library for development. Builds and downloads write into `KIWIX_DATA_DIR`.

See the [documentation map](docs/README.md) and [verification guide](docs/verification.md).
Run `python scripts/check_docs.py` after updating navigation or project state.

## Before opening a pull request

Run the same checks as CI.

```sh
uv run ruff check src tests
uv run ruff format --check src tests
uv run pytest
cd web && npx tsc --noEmit -p . && npm test && npm run build
```

- Keep a pull request to one change, and add tests for what it changes.
- Add a line under "Unreleased" in [CHANGELOG.md](CHANGELOG.md) for anything a user would
  notice.
- Update the README when you add or change a setting, an environment variable or a page.
- Write code that reads like the code around it, and user-facing text in plain words.
- New dependencies need a reason, and a licence compatible with the GPL v3.

## Upstream synchronization

Keep origin pointed at Enoa-devteam/Narthex. The base is Zim Pro v0.5.4
(8591d52beeb5d1bc6f4f00dabcb20eb8ff85a458). Add upstream once.

```sh
git remote add --no-tags upstream https://github.com/magicstack-llp/zim-pro.git
git fetch --no-tags upstream master
git log --oneline 8591d52..upstream/master
git switch -c sync/zim-pro origin/main
```

Review selected changes in a PR against main. Preserve copyright notices,
record modifications, check packaging and offline behavior. Do not mirror
tags or restore upstream publishing. Build from a clean checkout. Keep
evaluation records, archives, models and private settings out of artifacts.

## Licence

Narthex and its upstream Zim Pro are licensed under the [GNU General Public License v3.0](LICENSE). By contributing,
you agree that your contributions are licensed under the same terms.
