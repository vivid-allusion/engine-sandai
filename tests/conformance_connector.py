"""The four answers the conformance suite needs from this engine."""

from __future__ import annotations

import re

from engine_conformance import Behaviours, Call, Connector, Provider


class Connector(Connector):
    package = "engine_sandai"

    entries = {"text_to_image": "VID-Models/magi-2-text-to-video.toml"}

    provider_modules = ()
    #: Sand.ai wraps the prompt in ``parts``.
    flat_payload = False

    def install(self, monkeypatch, behaviours: Behaviours) -> Provider:
        provider = Provider()
        state = {"submit": list(behaviours.submit_errors), "polls": 0}

        class FakeClient:
            def request_json(self, method, path, payload=None, *, headers=None, params=None):
                if method == "POST":
                    flat = {re.sub(r"[A-Z]", lambda m: "_" + m[0].lower(), k): v for k, v in payload.items()}
                    flat["prompt"] = payload["parts"][0]["text"]
                    provider.calls.append(Call(kind="submit", payload=flat, path=path))
                    if behaviours.submit_error is not None:
                        raise behaviours.submit_error
                    if state["submit"]:
                        raise state["submit"].pop(0)
                    return {"id": "job-1"}

                provider.calls.append(Call(kind="poll", path=path))
                if behaviours.poll_error is not None:
                    raise behaviours.poll_error
                statuses = behaviours.poll_statuses
                index = min(state["polls"], len(statuses) - 1)
                state["polls"] += 1
                status = {"completed": "succeeded", "running": "processing"}.get(statuses[index], statuses[index])
                record = {"id": "job-1", "status": status}
                if status == "succeeded":
                    record["output"] = {"videoUrl": behaviours.result_urls[0]} if behaviours.result_urls else None
                return record

            def download(self, url):
                provider.downloads.append(url)
                provider.calls.append(Call(kind="download", url=url))
                if behaviours.download_error is not None:
                    raise behaviours.download_error
                return behaviours.result_bytes

        fake = FakeClient()
        monkeypatch.setattr(self.engine_class(), "_client", lambda _self: fake)
        return provider
