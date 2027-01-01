"""Smoke tests for the Reddit notifier (zero network, zero credentials)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import notifier


def _child(pid, num_comments=0, locked=False):
    return {"data": {"id": pid, "num_comments": num_comments, "locked": locked,
                     "subreddit": "SaaS", "title": "t", "permalink": f"/r/SaaS/{pid}"}}


class TestConfig(unittest.TestCase):
    def test_missing_env_raises_clear_error(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(notifier.ConfigError) as ctx:
                notifier.load_config()
        msg = str(ctx.exception)
        self.assertIn("REDDIT_CLIENT_ID", msg, "error must name the missing variable")

    def test_import_does_not_require_credentials(self):
        """REGRESSION: module-level os.environ reads made the file unimportable in CI."""
        with mock.patch.dict(os.environ, {}, clear=True):
            import importlib
            importlib.reload(notifier)   # must not raise

    def test_config_loads_when_present(self):
        env = {"REDDIT_CLIENT_ID": "a", "REDDIT_CLIENT_SECRET": "b", "REDDIT_PASSWORD": "c"}
        with mock.patch.dict(os.environ, env, clear=True):
            cfg = notifier.load_config()
        self.assertEqual(cfg["client_id"], "a")
        self.assertIn("by /u/", cfg["user_agent"])


class TestFindUnanswered(unittest.TestCase):
    def test_only_zero_comment_unlocked_posts(self):
        children = [_child("a", 0), _child("b", 3), _child("c", 0, locked=True)]
        posts = notifier.find_unanswered(children, set())
        self.assertEqual([p["id"] for p in posts], ["a"])

    def test_seen_ids_are_not_reported_twice(self):
        seen = set()
        first = notifier.find_unanswered([_child("x")], seen)
        second = notifier.find_unanswered([_child("x")], seen)
        self.assertEqual(len(first), 1)
        self.assertEqual(second, [], "the same post must never be reported twice")

    def test_malformed_entries_are_skipped(self):
        children = [{}, {"data": None}, {"data": {"id": None}}, _child("ok")]
        posts = notifier.find_unanswered(children, set())
        self.assertEqual([p["id"] for p in posts], ["ok"])


if __name__ == "__main__":
    unittest.main()
