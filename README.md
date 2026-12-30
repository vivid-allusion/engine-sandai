# engine-sandai

> **Unofficial.** This is an independent, open-source client for Sand.ai's documented API. Sand.ai did not make it and does not endorse or sponsor it, and we are not affiliated with Sand.ai. The engine is named after the service it connects to. Sand.ai and the model names used here belong to their owners. You use Sand.ai with your own account and your own key, under Sand.ai's own terms.

A Sand.ai (https://sand.ai) engine: MAGI-2 video through one key, `SAND_AI_API_KEY`. It gives the Image and Video
Generators one uniform interface, so they never talk to the provider directly.

| Model | Starts from |
|---|---|
| `magi-2-text-to-video` | words |
| `magi-2-image-to-video` | a first frame, or a first and a last frame |
| `magi-2-reference-to-video` | reference pictures, videos and sound |

Sand.ai has no public model list, so the list, its settings and its prices are read from Sand.ai's own pages
(https://platform.sand.ai/docs/: `model-pricing`, `create-generation`, `ark-generations`). To bring it up to date:

```
python scripts/refresh_models.py
```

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

## Scope

Video only. Chat, embedding and speech models are left out.

MIT licence.
