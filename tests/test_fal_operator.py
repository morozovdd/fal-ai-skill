from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from fal_operator.api import load_fal_key
from fal_operator.cli import build_arguments, parse_assignment, reduce_for_probe
from fal_operator.policy import choose_probe_candidate, classify_task, rank_candidates
from fal_operator.session import SessionStore


class PolicyTests(unittest.TestCase):
    def test_classify_image_to_video_from_image_file(self) -> None:
        profile = classify_task("make a dramatic teaser video", ["input.png"])
        self.assertEqual(profile.category, "image-to-video")
        self.assertTrue(profile.needs_media_input)

    def test_background_word_without_input_stays_text_to_image(self) -> None:
        profile = classify_task("generate a simple flat logo-style red circle on white background")
        self.assertEqual(profile.category, "text-to-image")
        self.assertFalse(profile.needs_media_input)

    def test_rank_candidates_prefers_category_match(self) -> None:
        profile = classify_task("generate a product image")
        models = [
            {"endpoint_id": "fal-ai/wrong", "category": "text-to-video"},
            {
                "endpoint_id": "fal-ai/right",
                "category": "text-to-image",
                "pricing": {"unit_price": 0.03, "unit": "image", "currency": "USD"},
            },
        ]
        ranked = rank_candidates(models, profile)
        self.assertEqual(ranked[0]["endpoint_id"], "fal-ai/right")

    def test_choose_probe_candidate_prefers_cheaper_option(self) -> None:
        candidates = [
            {"endpoint_id": "expensive", "score": 80, "pricing": {"unit_price": 0.3, "unit": "image"}},
            {"endpoint_id": "cheap", "score": 50, "pricing": {"unit_price": 0.05, "unit": "image"}},
        ]
        selected = choose_probe_candidate(candidates)
        assert selected is not None
        self.assertEqual(selected["endpoint_id"], "cheap")


class CliHelperTests(unittest.TestCase):
    def test_parse_assignment_supports_json_values(self) -> None:
        key, value = parse_assignment("num_images=2")
        self.assertEqual(key, "num_images")
        self.assertEqual(value, 2)

    def test_build_arguments_maps_assets(self) -> None:
        args = type(
            "Args",
            (),
            {
                "input_json": None,
                "set": [],
                "prompt": None,
                "intent": "describe this image",
            },
        )()
        profile = classify_task("describe this image", ["photo.jpg"])
        arguments = build_arguments(
            args,
            [{"path": "photo.jpg", "url": "https://example.com/photo.jpg", "content_type": "image/jpeg"}],
            profile,
        )
        self.assertEqual(arguments["image_url"], "https://example.com/photo.jpg")

    def test_reduce_for_probe_reduces_duration(self) -> None:
        probe = reduce_for_probe({"duration": "8", "resolution": "1080p"}, classify_task("make a video"))
        self.assertEqual(probe["duration"], "3")
        self.assertEqual(probe["resolution"], "720p")


class SessionTests(unittest.TestCase):
    def test_session_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = SessionStore(Path(tmpdir))
            session = store.create(intent="make an image", command="run", constraints={"budget": 1.0})
            path = store.save(session)
            loaded = store.load(path)
            self.assertEqual(session["session_id"], loaded["session_id"])
            self.assertEqual(loaded["constraints"]["budget"], 1.0)


class EnvTests(unittest.TestCase):
    def test_load_fal_key_from_repo_env_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            env_path = Path(tmpdir) / ".env"
            env_path.write_text("FAL_KEY=test-secret\n", encoding="utf-8")
            original_cwd = Path.cwd()
            try:
                os.chdir(tmpdir)
                self.assertEqual(load_fal_key(), "test-secret")
            finally:
                os.chdir(original_cwd)


if __name__ == "__main__":
    unittest.main()
