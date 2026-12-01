---
description: How to set up, test, document and contribute to mcflayer.
---

# Contributing

## What you'll learn

- How to set up the development environment.
- The checks a change must pass.
- How to add docs, examples and events without breaking the site.
- The conventions this project follows.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
pip install -r requirements-docs.txt
```

The distribution is `mcflayer`; the import package is `pyflayer`.

## Checks before a pull request

```bash
.venv/bin/python -m pytest -q          # test suite
python -m compileall examples          # examples must compile
mkdocs build --strict                  # docs must build with no warnings
```

If the project has `ruff`, `mypy --strict`, `pyright` and `import-linter` configured, run them too;
they are part of the CI gate described in [Architecture](architecture.md).

## Source of truth

- `src/pyflayer/` is authoritative for behaviour, signatures and defaults.
- Docs must not invent parameters, exceptions or payloads. When in doubt, read the source or the
  docstring renderer.
- Do not change library behaviour while editing docs. If you find a real bug, fix it separately or
  record it.

## Documentation conventions

Every page:

- starts with front-matter `description:`;
- has a **What you'll learn** list near the top;
- ends with **Next steps** links;
- has at least one table or diagram per concept;
- uses admonitions only for real gotchas;
- links with relative paths that survive `mkdocs build --strict`.

Every API entry follows the same template: summary, when to use, parameters, returns, raises,
notes/gotchas, example, see also.

Every event entry: when it fires, handler signature, payload table, two registration styles,
notes.

### Adding an event

1. Add the dataclass in `src/pyflayer/events/catalog.py` and export it.
2. Update `reference/events/index.md` and the matching group page.
3. Update the [Events API](reference/api/events.md) if the bus surface changed.
4. If it changes state, update the relevant concept page.

### Adding an API page

Add a `reference/api/<area>.md` page, add it to the `nav` in `mkdocs.yml`, and include a
`::: pyflayer.<module>` block so the exhaustive renderer stays in sync.

### Adding an example

Put runnable code in `examples/`, keep it importable, and reference it from a doc page. Examples must
compile under `python -m compileall examples`. Prefer `FakeServer` when an example can run offline.

## Style

- Python 3.11+, fully typed, `from __future__ import annotations`.
- Prefer `async def` for anything that touches the bot.
- Never swallow `asyncio.CancelledError`.
- Keep user-facing docs with the user, and design history under `internals/`.

## Reporting doc issues

Documentation inconsistencies go in [DOC_ISSUES](DOC_ISSUES.md): what the docs say, what the source
does, and where. Real behaviour bugs belong in the issue tracker with a reproduction.

## Next steps

- [Architecture](architecture.md) — the layer rules you must respect.
- [Concepts overview](concepts/index.md) — the model behind the code.
- [Roadmap](roadmap.md) — open verification gates.
