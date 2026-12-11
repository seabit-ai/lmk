import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from lmk.engine import FakeEngine, LoadedModel
from lmk.server import LmkServer


@pytest.fixture
def server():
    engine = FakeEngine(LoadedModel(id="kitten-27b", path=Path("/m/x"), context_length=200000,
                                    requested_context_length=262144),
                        cache={"dir": "/c/abc", "used_bytes": 10, "max_bytes": 100, "records": 2})
    srv = LmkServer(engine, "127.0.0.1", 0, build="abc1234")
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv
    srv.shutdown()


def get(srv, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{srv.port}{path}", timeout=5) as r:
        return r.status, json.loads(r.read())


def test_status_reports_the_resident_model(server):
    status, body = get(server, "/lmk/v1/status")
    assert status == 200
    assert body["build"] == "abc1234"
    assert body["model"].pop("mac_memory_gb") > 0   # this Mac's, for "KV cache 16-bit (automatic for a 96 GB Mac)"
    # context_length is the value in use; the request is reported next to it so a lowered window is visible
    assert body["model"] == {"id": "kitten-27b", "path": "/m/x", "context_length": 200000,
                             "requested_context_length": 262144, "input_modalities": ["text"], "thinking": True,
                             "reasoning_effort": None, "reasoning_effort_set": False, "reasoning_effort_levels": [],
                             "kv_cache_bits": 16, "kv_cache_bits_auto": False,
                             "speculative_decoding": False, "draft_kind": None, "draft_weights": None,
                             "ngram_table_on_ssd_bytes": 0, "ngram_table_auto": True,
                             "experimental_speed_projection": None}
    assert body["draft"] is None   # no draft model: nothing to count
    assert body["cache"] == {"dir": "/c/abc", "used_bytes": 10, "max_bytes": 100, "records": 2}
    assert body["sampling_defaults"] == {}   # FakeEngine has no generation_config; MlxEngine reads the model's
    assert body["in_flight"] == []
    assert body["uptime_ms"] >= 0


def test_openai_models_lists_exactly_the_resident_model(server):
    _, body = get(server, "/v1/models")
    assert [m["id"] for m in body["data"]] == ["kitten-27b"]


def test_openai_models_carries_the_context_in_use_under_the_names_agents_read(server):
    _, body = get(server, "/v1/models")
    model = body["data"][0]   # in use 200,000, not the 262,144 that was asked for
    assert model["context_length"] == 200000 and model["max_model_len"] == 200000


def test_unknown_route_is_a_json_404(server):
    with pytest.raises(urllib.error.HTTPError) as e:
        get(server, "/nope")
    assert e.value.code == 404
    assert json.loads(e.value.read())["error"]["type"] == "not_found"
