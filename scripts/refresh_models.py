"""Write the video model TOMLs and standby profiles from Sand.ai's documentation pages.

    python scripts/refresh_models.py               # reads platform.sand.ai
    python scripts/refresh_models.py --docs DIR    # reads DIR/<page>.html
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine_sandai import transport  # noqa: E402

TOMLS = ROOT / "engine_sandai" / "endpoints" / "VID-Models"
STANDBY = ROOT / "engine_sandai" / "profiles" / "standby" / "VID"
DOCS = "https://platform.sand.ai/docs"
PAGES = ("model-pricing", "create-generation", "ark-generations")

#: way: file suffix, label for a new model, the other [general] lines, its slots.
WAYS = {
    "words": ("text-to-video", "Text to video API", ['prompt = "required"'], []),
    "frames": ("image-to-video", "Image to video API",
               ['prompt = "optional"', 'image_url_param = "image_url"'], ["end_image_url"]),
    "references": ("reference-to-video", "Reference to video", ['prompt = "required"'],
                   ["reference_images", "reference_videos", "reference_audios"]),
}


class Tables(HTMLParser):
    """Every table row of a page, as its cells' text."""

    def __init__(self, page: str):
        super().__init__()
        self.rows: list[list[str]] = []
        self._cell = False
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            self.rows[-1].append("")
            self._cell = True

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self._cell = False

    def handle_data(self, data):
        if self._cell:
            self.rows[-1][-1] += data


def value(v) -> str:
    """A string or list of them; JSON writes each as TOML reads it."""
    return json.dumps(v, ensure_ascii=False)


def select(name: str, label: str, choices: list[str], default: str) -> list[str]:
    return ["", f"[params.{name}]", f"label = {value(label)}", 'type = "select"', f"default = {value(default)}",
            "options = [", *(f"  {{ value = {value(c)}, label = {value(c)} }}," for c in choices), "]"]


def read(pages: dict[str, str]) -> dict[str, tuple[str, str]]:
    """File stem -> (TOML, standby profile), for every model in the pricing table."""
    pricing = {row[0].strip(): [c.strip() for c in row[1:]] for row in Tables(pages["model-pricing"]).rows if row}
    if not pricing.get("Model"):
        sys.exit("no model table on the pricing page; nothing changed")
    native = {row[0]: row[-1] for row in Tables(pages["create-generation"]).rows if row}
    ark = {row[0]: row[-1] for row in Tables(pages["ark-generations"]).rows if row}
    low, high = map(int, re.search(r"(\d+)–(\d+) whole seconds", ark["duration"]).groups())
    seed_low, seed_high = re.search(r"from (\d+) to (\d+)", native["seed"]).groups()
    ratios = list(dict.fromkeys(re.findall(r"\d+:\d+|adaptive", ark["ratio"])))
    duration, ratio = min(max(5, low), high), "16:9" if "16:9" in ratios else ratios[0]

    files = {}
    for column, model in enumerate(pricing["Model"]):
        resolutions = [r.strip() for r in pricing["Resolution"][column].split(",")]
        real, batch = (pricing[f"{kind} API pricing"][column].removesuffix(" USD/s") for kind in ("Real-time", "Batch"))
        note = (f"USD {real} per second of video at {', '.join(resolutions)} on the real-time API "
                f"(USD {batch} on the batch API), from platform.sand.ai/docs/model-pricing")
        for way, (suffix, title, general, slots) in WAYS.items():
            stem = f"{model}-{suffix}"
            path = TOMLS / f"{stem}.toml"
            old = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
            label = old.get("label", f"{model.upper()} — {title}")
            description = old.get("description", label)
            slots = old.get("general", {}).get("slots", slots)
            endpoint = model if way == "words" else stem
            toml = [f"id = {value(stem)}", f"label = {value(label)}", 'category = "VID"', 'platform = "sandai"',
                    f"endpoint = {value(endpoint)}", f"description = {value(description)}",
                    "", "[pricing]", f"note = {value(note)}",
                    "", "[general]", 'kind = "video"', f"model = {value(model)}", f"way = {value(way)}", *general,
                    *([f"slots = {value(slots)}"] if slots else []), 'duration_param_name = "duration"',
                    "", "[params.seed]", 'label = "Seed"', 'type = "integer"', f"min = {seed_low}",
                    f"max = {seed_high}",
                    "", "[params.duration]", 'label = "Duration"', 'type = "integer"', f"default = {duration}",
                    f"min = {low}", f"max = {high}",
                    *select("resolution", "Resolution", resolutions, resolutions[0]),
                    *select("aspect_ratio", "Aspect Ratio", ratios, ratio),
                    "", "[params.generate_audio]", 'label = "Generate Audio"', 'type = "boolean"', "default = true",
                    "", "[params.enhance_prompt]", 'label = "Enhance Prompt"', 'type = "boolean"']
            media = ["image_url_param: image_url", "slots:", *(f"  - {s}" for s in slots)] if way == "frames" else []
            profile = ["platform: sandai", "media_type: video", f"endpoint: {endpoint}", f"description: {label}",
                       "parameters:", f"  duration: {duration}", f"  resolution: {value(resolutions[0])}",
                       f"  aspect_ratio: {value(ratio)}", "  generate_audio: true", *media,
                       'prompt_prefix: ""', 'prompt_suffix: ""']
            files[stem] = "\n".join(toml) + "\n", "\n".join(profile) + "\n"
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--docs", type=Path, metavar="DIR", help="folder of the saved pages")
    folder = parser.parse_args().docs
    client = transport.Client(api_key="")
    # Everything is rendered before anything is removed, so a failed run leaves the list as it was.
    files = read({name: (folder / f"{name}.html").read_text(encoding="utf-8") if folder
                  else client.download(f"{DOCS}/{name}/").decode("utf-8") for name in PAGES})
    for old in [*TOMLS.glob("*.toml"), *STANDBY.glob("*.yaml")]:
        old.unlink()
    for stem, (toml, profile) in files.items():
        (TOMLS / f"{stem}.toml").write_text(toml, encoding="utf-8", newline="\n")
        (STANDBY / f"{stem}.yaml").write_text(profile, encoding="utf-8", newline="\n")
    print(f"{len(files)} video models written")


if __name__ == "__main__":
    main()
