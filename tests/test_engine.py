"""The engine's own behaviour, with the provider faked.

The shared conformance suite asserts the fleet contract; this file keeps the
provider-specific promise: a happy path, a refused empty prompt, and a failure
reported per file.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine_sandai import Engine, EngineError, InputFile  # noqa: E402
from engine_sandai.catalog import load_catalog  # noqa: E402
from engine_sandai.transport import ProviderError  # noqa: E402

SAMPLE = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 8
TEXT_MODEL = 'magi-2'


class FakeClient:
    def __init__(self, script, payload=SAMPLE):
        self.script = list(script)
        self.payload = payload
        self.calls = []

    def request_json(self, method, path, payload=None, *, headers=None, params=None):
        self.calls.append({"method": method, "path": path, "payload": payload})
        if not self.script:
            raise AssertionError("unexpected extra request")
        response = self.script.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def download(self, url):
        return self.payload

    def upload(self, path, file):
        self.calls.append({"method": "UPLOAD", "path": path, "file": file.name})
        response = self.script.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def make_engine(tmp_path, monkeypatch, client, **profile):
    monkeypatch.setattr(Engine, "_client", lambda self: client)
    base = {
        "platform": 'sandai',
        "endpoint": TEXT_MODEL,
        "media_type": 'video',
        "parameters": {},
        "poll_interval": 0,
        "timeout_seconds": 0,
        "retry_on_429": 0,
    }
    base.update(profile)
    return Engine(base, tmp_path, api_key="test-key")


def an_input(tmp_path, prompt="a paper lantern"):
    path = tmp_path / "input.md"
    path.write_text(prompt + "\n")
    return InputFile(path=path, prompt=prompt)


def test_a_good_run_saves_a_file_and_records_the_payload(tmp_path, monkeypatch):
    client = FakeClient([
        {"id": "job-1"},
        {"id": "job-1", "status": "queued"},
        {"id": "job-1", "status": "succeeded", "output": {"videoUrl": "https://cdn.invalid/out"}},
    ])
    parameters = {"duration": 6, "aspect_ratio": "9:16", "generate_audio": False}
    results = make_engine(tmp_path, monkeypatch, client, parameters=parameters).run([an_input(tmp_path)])
    assert [result.status for result in results] == ["ok"]
    assert results[0].path.suffix == ".mp4"
    assert client.calls[0]["payload"] == {
        "model": "magi-2",
        "parts": [{"type": "text", "text": "a paper lantern"}],
        "duration": 6,
        "aspectRatio": "9:16",
        "generateAudio": False,
    }


def test_a_failed_generation_shows_sand_ais_message(tmp_path, monkeypatch):
    client = FakeClient([
        {"id": "job-1"},
        {"id": "job-1", "status": "failed", "error": {"code": "x", "message": "refused"}},
    ])
    results = make_engine(tmp_path, monkeypatch, client).run([an_input(tmp_path)])
    assert results[0].status == "error"
    assert "refused" in results[0].error_msg


def test_a_refused_create_is_sent_once(tmp_path, monkeypatch):
    client = FakeClient([ProviderError(503, "busy")])
    results = make_engine(tmp_path, monkeypatch, client, retry_on_429=4).run([an_input(tmp_path)])
    assert results[0].status == "error"
    assert [call["method"] for call in client.calls] == ["POST"]


def test_an_empty_prompt_fails_before_any_call(tmp_path, monkeypatch):
    client = FakeClient([])
    results = make_engine(tmp_path, monkeypatch, client).run([an_input(tmp_path, prompt="")])
    assert results[0].status == "error"
    assert client.calls == []


def test_a_fatal_error_stops_the_batch(tmp_path, monkeypatch):
    client = FakeClient([ProviderError(401, "unauthorized")])
    results = make_engine(tmp_path, monkeypatch, client).run(
        [an_input(tmp_path), an_input(tmp_path)]
    )
    assert len(results) == 1


def test_the_catalogue_parses():
    assert len(load_catalog()) >= 1


def a_reference_run(tmp_path, monkeypatch, client, refs, urls=()):
    for name in ("face.png", "walk.mp4", "wind.wav"):
        (tmp_path / name).write_bytes(b"x")
    item = an_input(tmp_path)
    item.reference_urls = list(urls)
    item.references = refs
    return make_engine(tmp_path, monkeypatch, client, endpoint="magi-2-reference-to-video").run([item])


def test_references_are_uploaded_once_and_sent_as_parts_in_order(tmp_path, monkeypatch):
    big = 9007199254740993
    client = FakeClient([
        {"id": big},
        {"id": big + 1},
        {"id": big + 2},
        {"id": "job-1"},
        {"id": "job-1", "status": "succeeded", "output": {"videoUrl": "https://cdn.invalid/out"}},
    ])
    refs = {
        "reference_images": [str(tmp_path / "face.png"), "https://example.com/a.png"],
        "reference_videos": [str(tmp_path / "walk.mp4")],
        "reference_audios": [str(tmp_path / "wind.wav")],
    }
    results = a_reference_run(tmp_path, monkeypatch, client, refs)
    assert [r.status for r in results] == ["ok"]
    assert [c["file"] for c in client.calls if c["method"] == "UPLOAD"] == ["face.png", "walk.mp4", "wind.wav"]
    assert client.calls[3]["payload"]["model"] == "magi-2"
    assert client.calls[3]["payload"]["parts"] == [
        {"type": "text", "text": "a paper lantern"},
        {"type": "reference_image", "image": {"assetId": str(big)}},
        {"type": "reference_image", "image": {"url": "https://example.com/a.png"}},
        {"type": "reference_video", "video": {"assetId": str(big + 1)}},
        {"type": "reference_audio", "audio": {"assetId": str(big + 2)}},
    ]


def test_too_many_references_stop_before_anything_is_sent(tmp_path, monkeypatch):
    client = FakeClient([])
    results = a_reference_run(tmp_path, monkeypatch, client, {"reference_audios": ["https://e.com/s.wav"] * 6})
    assert results[0].status == "error"
    assert "at most 5" in results[0].error_msg
    assert client.calls == []


def test_a_refused_upload_is_the_items_error_and_no_create_is_sent(tmp_path, monkeypatch):
    client = FakeClient([ProviderError(400, "unsupported file extension", {"code": "00200"})])
    results = a_reference_run(tmp_path, monkeypatch, client, {"reference_images": [str(tmp_path / "face.png")]})
    assert results[0].status == "error"
    assert "unsupported file extension" in results[0].error_msg
    assert [c["method"] for c in client.calls] == ["UPLOAD"]
