import copy
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("sync_profile", Path(__file__).resolve().parents[1] / "scripts/sync_profile.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


def repo(name, ident, **kwargs):
    return {"name": name, "id": ident, "owner": {"login": "owner"}, "private": False,
            "visibility": "public", "description": "An app", "fork": False, **kwargs}


class ProfileSyncTests(unittest.TestCase):
    def setUp(self):
        self.config = {"owner": "owner", "categories": ["Tools", "待分类"], "exclude": [],
                       "repositories": [{"name": "app", "id": 1, "category": "Tools"}],
                       "quick_links": [{"label": "Tools", "repositories": ["app"]}]}
        self.readme = ("Personal introduction\n<!-- PROFILE-QUICKLINKS:START -->\nold\n"
                       "<!-- PROFILE-QUICKLINKS:END -->\nManual notes\n"
                       "<!-- PROFILE-DIRECTORY:START -->\nold\n"
                       "<!-- PROFILE-DIRECTORY:END -->\nPersonal footer\n")

    def test_new_repo_pending_and_manual_content_preserved(self):
        text = sync.generate(self.readme, [repo("app", 1), repo("new", 2)], self.config)
        self.assertIn("待分类", text)
        self.assertIn("[new]", text)
        self.assertTrue(text.startswith("Personal introduction\n"))
        self.assertIn("Manual notes", text)
        self.assertTrue(text.endswith("Personal footer\n"))

    def test_deleted_or_private_repo_removed_from_both_regions(self):
        for repositories in ([], [repo("app", 1, private=True, visibility="private")]):
            with self.subTest(repositories=repositories):
                text = sync.generate(self.readme, repositories, self.config)
                self.assertNotIn("[app]", text)
                self.assertNotIn("owner/app", text)

    def test_rename_keeps_category_and_quick_link_by_id(self):
        quick, directory = sync.render([repo("renamed", 1)], self.config)
        self.assertIn("owner/renamed", quick)
        self.assertIn("<strong>Tools</strong> · 1 个", directory)
        self.assertNotIn("待分类", directory)

    def test_profile_other_owners_and_unknown_privacy_are_excluded(self):
        repositories = [repo("owner", 4), repo("foreign", 5, owner={"login": "other"}),
                        repo("unknown", 6, private=None), repo("disabled", 7, disabled=True)]
        _, directory = sync.render(repositories, self.config)
        self.assertIn("**0**", directory)

    def test_render_is_stable_and_escapes_descriptions(self):
        repositories = [repo("app", 1, description="<script>x</script> | [link](evil)\nnext", archived=True)]
        first = sync.generate(self.readme, repositories, self.config)
        self.assertEqual(first, sync.generate(first, repositories, self.config))
        self.assertNotIn("<script>", first)
        self.assertIn("\\|", first)
        self.assertIn("\\[link\\]", first)
        self.assertIn("已归档", first)

    def test_pagination_fetches_all_pages_and_failure_does_not_render(self):
        calls = []
        def get(path):
            calls.append(path)
            return [repo("r" + str(i), i) for i in range(100)] if len(calls) == 1 else [repo("last", 101)]
        self.assertEqual(len(sync.fetch_repositories("owner", get)), 101)
        self.assertIn("page=2", calls[1])
        with self.assertRaises(ValueError):
            sync.fetch_repositories("owner", lambda path: [])

    def test_missing_marker_or_unknown_category_stops_update(self):
        with self.assertRaises(ValueError):
            sync.generate("No markers", [repo("app", 1)], self.config)
        bad = copy.deepcopy(self.config)
        bad["repositories"][0]["category"] = "typo"
        with self.assertRaises(ValueError):
            sync.generate(self.readme, [repo("app", 1)], bad)


if __name__ == "__main__":
    unittest.main()
