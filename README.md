# engine-sandai

Engine wrapper for **sandai** — the uniform interface that the Image and
Video Generators call instead of talking to the provider directly.

Scaffolded by `new_engine.py`; the entry below is from Sand.ai's own pages.

| Endpoint | Media | Prompt | Summary |
|---|---|---|---|
| `magi-2` | VID | required | MAGI-2 text to video |

First slice: words only. First/last frame and references come later.

## The interface

```python
from engine_sandai import Engine, InputFile

engine = Engine(profile, output_dir, api_key=None, on_progress=None)
results = engine.run([InputFile(path=..., prompt=...)])
```

`Engine.__init__` is pure. `run()` returns one result per input file, or one
per saved asset, and never raises for a per-file failure — `EngineError` is
reserved for pre-flight (missing endpoint, bad concurrency, missing key).

## Setup

```
export SAND_AI_API_KEY=...
pip install -r requirements.txt
```

Sand's own pages call the key `SAND_API_KEY`; this engine reads `SAND_AI_API_KEY`.

Base URL: `https://api.sand.ai`

## Tests

```
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

Two suites run: this engine's own tests, and the shared conformance suite
(`engine-conformance`) that every engine in the fleet must pass. Passing it is
the gate.

## Before this ships

- [ ] fill in `[pricing]` in each catalogue entry from the provider's page;
- [ ] prove one real call per endpoint and record it with
      `engine-mgmt/tools/engine_status.py record`, then `write`;
- [ ] check the `[general]` block of each entry against the provider's schema —
      a media key the scaffold could not recognise is a 400 waiting to happen.

## Scope

Image and video only (`engine-mgmt/SCOPE.md`). Chat, embedding and speech
models are observed and skipped, never carried.
