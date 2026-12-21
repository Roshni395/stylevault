"""Runs the real local model. Skipped when Ollama or the configured model is not available."""
import time

import pytest
from factories import assert_complete, profile, sample_inventory

from stylevault import stylist
from stylevault.config import Settings

pytestmark = pytest.mark.ollama

EVENTS = [
    {"description": "college fest, daytime", "occasion": "college", "time_of_day": "afternoon"},
    {"description": "friend's sangeet, evening, outdoors", "occasion": "sangeet", "time_of_day": "evening", "setting": "outdoors"},
    {"description": "job interview, morning", "occasion": "interview", "time_of_day": "morning"},
]


@pytest.fixture(scope="module")
def live_settings(tmp_path_factory) -> Settings:
    from stylevault.config import load_settings

    settings = load_settings(tmp_path_factory.mktemp("ollama-data"))
    settings = Settings(**{**settings.__dict__, "llm_timeout": 400.0})
    if not stylist.ollama_available(settings):
        pytest.skip(f"Ollama with {settings.llm_model} is not running")
    return settings


@pytest.mark.parametrize("event", EVENTS, ids=[e["occasion"] for e in EVENTS])
def test_real_llm_returns_valid_complete_looks(event, live_settings):
    items = sample_inventory()
    by_id = {i["id"]: i for i in items}
    started = time.time()
    result = stylist.suggest(items, profile(avoid=["yellow"]), event, live_settings)
    print(f"\n{event['description']}: {time.time() - started:.1f}s, source={result['source']}")
    assert result["source"] == "llm"
    assert len(result["looks"]) == 3
    for look in result["looks"]:
        assert_complete(look, by_id)
        assert all(i in by_id for slot in ("outfit_ids", "footwear_ids", "jewellery_ids", "makeup_ids", "accessory_ids") for i in look[slot])
