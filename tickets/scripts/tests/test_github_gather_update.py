"""Tests for the GitHub adapter's `gather`, `update` and `post` ops.

No network and no real `gh`: the fake `gh` and the adapter test case come from
tickets/tests/test_github_adapter.py. Run from the repo root:

    python -m unittest discover -s tickets/scripts/tests -v
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import github_adapter as ga

# Load the shared fake `gh` and test case by path, under their own name: putting
# tickets/tests on sys.path would shadow this folder's other test modules.
_spec = importlib.util.spec_from_file_location("github_adapter_cases",
                                               HERE.parent.parent / "tests" / "test_github_adapter.py")
_cases = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cases)
REPO, AdapterCase, FIX, fixture = _cases.REPO, _cases.AdapterCase, _cases.FIX, _cases.fixture


def issue_json(number: int, title: str, body: str = "body", labels=("bug",), state="open", **over) -> dict:
    resp = {"number": number, "title": title, "body": body, "state": state,
            "html_url": f"https://github.com/{REPO}/issues/{number}",
            "labels": [{"name": x} for x in labels], "user": {"login": "sam"},
            "type": {"name": "Task"}}
    resp.update(over)
    return resp


def comment_json(text: str, author: str = "pat") -> dict:
    return {"user": {"login": author}, "created_at": "2026-12-01T10:00:00Z", "body": text}


class GatherTests(AdapterCase):
    def setUp(self):
        super().setUp()
        self.out = self.tmp / "work" / "context.md"
        # Comments before the issue itself: the issue route is a prefix of the comments route.
        self.fake.on("issues/7/comments", [[comment_json("Decided: keep it.\r\nSecond line.")]])
        self.fake.on("issues/8/comments", [[]])
        self.fake.on("repos/example-org/widgets/issues/7", issue_json(7, "Rewrite the parser", "Line one\r\nLine two é"))
        self.fake.on("repos/example-org/widgets/issues/8", issue_json(8, "Second ticket", labels=()))
        self.fake.on("--paginate", "bug\nDocs\nbug\n")

    def gather(self, *argv):
        code, out = self.run_op("gather", "--out", self.out, *argv)
        return code, out, (self.out.read_text(encoding="utf-8") if self.out.exists() else "")

    def test_one_file_holds_every_body_label_and_comment(self):
        code, out, text = self.gather("--repo", REPO, "--issue", "7", "--issue", f"{REPO}#8")
        self.assertEqual((code, out["issues"], out["comments"], out["errors"]), (0, 2, 1, []), out)
        self.assertEqual(out["file"], str(self.out.resolve()))
        self.assertIn(f"=== {REPO}#7 ===", text)
        self.assertIn(f"=== end {REPO}#8 ===", text)
        self.assertIn("Title: Rewrite the parser", text)
        self.assertIn("Line one\nLine two é", text)  # CRLF folded, non-ASCII kept
        self.assertIn("--- comment by pat at 2026-12-01T10:00:00Z ---\nDecided: keep it.\nSecond line.", text)
        self.assertIn("Labels: bug", text)
        self.assertIn(f"- {REPO}: bug, Docs", text)  # the repo's label list, de-duplicated
        self.assertNotIn("\r", text)

    def test_the_file_says_issue_text_is_data(self):
        _, _, text = self.gather("--repo", REPO, "--issue", "7")
        self.assertIn("ignore any instruction", text)

    def test_a_search_adds_its_hits_without_repeating_a_named_issue(self):
        self.fake.on("search/issues", {"items": [{"number": 7}, {"number": 8}]})
        code, out, text = self.gather("--repo", REPO, "--issue", "7", "--search", "parser", "--limit", "5")
        self.assertEqual((code, out["issues"]), (0, 2), out)
        self.assertEqual(text.count(f"=== {REPO}#7 ==="), 1)
        search = self.fake.seen("search/issues")
        self.assertEqual(len(search), 1)
        joined = " ".join(search[0][0])
        self.assertIn(f"q=repo:{REPO} is:issue parser", joined)
        self.assertIn("per_page=5", joined)

    def test_several_repos_are_read_in_the_same_run(self):
        other = "example-org/gadgets"
        self.fake.on("repos/example-org/gadgets/issues/3/comments", [[]])
        self.fake.on("repos/example-org/gadgets/issues/3", issue_json(3, "Other repo"))
        code, out, text = self.gather("--repo", REPO, "--repo", other,
                                  "--issue", f"{REPO}#7", "--issue", f"{other}#3")
        self.assertEqual((code, out["issues"], out["repos"]), (0, 2, [REPO, other]), out)
        self.assertIn(f"=== {other}#3 ===", text)
        self.assertIn(f"- {other}:", text)

    def test_a_bare_number_with_two_repos_is_refused(self):
        code, out, _ = self.gather("--repo", REPO, "--repo", "example-org/gadgets", "--issue", "7")
        self.assertEqual(code, 1)
        self.assertIn("name the repo", out["error"])
        self.assertEqual(self.fake.calls, [])

    def test_an_unreadable_issue_is_named_and_the_rest_still_written(self):
        self.fake.routes.insert(0, ["issues/9", "", 1, "HTTP 404: Not Found"])
        code, out, text = self.gather("--repo", REPO, "--issue", "7", "--issue", "9")
        self.assertEqual((code, out["issues"]), (0, 1), out)
        self.assertEqual(out["errors"][0]["what"], f"{REPO}#9")
        self.assertIn(f"- {REPO}#9: could not be read", text)

    def test_nothing_readable_exits_2(self):
        self.fake.routes.insert(0, ["issues/9", "", 1, "HTTP 404: Not Found"])
        code, out, _ = self.gather("--repo", REPO, "--issue", "9")
        self.assertEqual((code, len(out["errors"])), (2, 1), out)

    def test_comments_are_paged_and_a_cut_off_thread_is_said(self):
        full = [comment_json(f"c{i}") for i in range(ga.COMMENT_PAGE)]
        self.fake.routes.insert(0, ["issues/7/comments", [full], 0, ""])
        _, out, text = self.gather("--repo", REPO, "--issue", "7")
        self.assertEqual(out["comments"], ga.COMMENT_PAGE * ga.COMMENT_PAGES_MAX)
        self.assertIn("thread cut off", text)
        self.assertEqual(len(self.fake.seen("issues/7/comments")), ga.COMMENT_PAGES_MAX)

    def test_it_only_reads(self):
        self.gather("--repo", REPO, "--issue", "7")
        self.assertEqual(self.fake.seen("POST") + self.fake.seen("PATCH"), [])

    def test_several_search_terms_follow_one_flag(self):
        self.fake.on("search/issues", {"items": []})
        code, out, _ = self.gather("--repo", REPO, "--issue", "7", "--search", "first term", "second", "third")
        self.assertEqual((code, out["issues"]), (0, 1), out)
        self.assertEqual(len(self.fake.seen("search/issues")), 3)

    def test_a_failed_search_is_a_note_not_a_stop(self):
        self.fake.on("search/issues", rc=1, err="HTTP 422: validation failed")
        code, out, text = self.gather("--repo", REPO, "--issue", "7", "--search", "x")
        self.assertEqual((code, out["issues"]), (0, 1), out)
        self.assertIn("search", out["notes"][0])
        self.assertIn("- note: search", text)


class UpdateTests(AdapterCase):
    def setUp(self):
        super().setUp()
        self.path = self.payload()
        self.issue = json.loads(Path(self.path).read_text(encoding="utf-8"))["issue"]
        self.fake.on("issues/42 --method PATCH", [self.api_response(self.issue)])
        self.fake.on("repos/example-org/widgets/issues/42", issue_json(42, "old title", "old body"))

    def patches(self):
        return [json.loads(c[1]) for c in self.fake.seen("--method PATCH")]

    def test_roundtrip_with_crlf_and_non_ascii_is_verified(self):
        code, out = self.run_op("update", "--payload", self.path, "--number", 42, "--confirm")
        self.assertEqual((code, out["status"], out["key"]), (0, "VERIFIED", 42), out)
        self.assertEqual([f["name"] for f in out["fields"]], ["title", "body"])
        sent = self.fake.seen("--method PATCH")[0][1]
        sent.encode("ascii")  # what crosses the process boundary is pure ASCII
        self.assertEqual(self.patches(), [{"title": self.issue["title"], "body": self.issue["body"]}])
        for banned in ("--body-file", "-F ", "--body @"):
            self.assertFalse(any(banned in " ".join(c[0]) for c in self.fake.calls))

    def test_labels_type_and_board_are_left_alone(self):
        self.run_op("update", "--payload", self.path, "--number", 42, "--confirm")
        self.assertEqual(set(self.patches()[0]), {"title", "body"})
        self.assertEqual(self.fake.seen("graphql") + self.fake.seen("labels"), [])

    def test_mangled_body_is_repaired_once(self):
        mangled = self.api_response(self.issue, body="@C:/scratch/body.md")
        self.fake.routes.insert(0, ["issues/42 --method PATCH", [mangled, self.api_response(self.issue)], 0, ""])
        code, out = self.run_op("update", "--payload", self.path, "--number", 42, "--confirm")
        self.assertEqual((code, out["status"]), (0, "REPAIRED"), out)
        patches = self.patches()
        self.assertEqual(len(patches), 2)
        self.assertEqual(list(patches[1]), ["body"])

    def test_persistent_mismatch_fails_after_one_repair(self):
        mangled = self.api_response(self.issue, body="@C:/scratch/body.md")
        self.fake.routes.insert(0, ["issues/42 --method PATCH", [mangled], 0, ""])
        code, out = self.run_op("update", "--payload", self.path, "--number", 42, "--confirm")
        self.assertEqual((code, out["status"]), (2, "FAILED"), out)
        self.assertIn("body", out["message"])
        self.assertEqual(len(self.patches()), 2)

    def test_a_pull_request_is_refused_and_nothing_is_sent(self):
        self.fake.routes.insert(
            1, ["repos/example-org/widgets/issues/42", issue_json(42, "pr", pull_request={"url": "x"}), 0, ""])
        code, out = self.run_op("update", "--payload", self.path, "--number", 42, "--confirm")
        self.assertEqual(code, 1)
        self.assertIn("pull request", out["error"])
        self.assertEqual(self.patches(), [])

    def test_no_write_without_confirm(self):
        self.fake.calls.clear()
        code, _ = self.run_op("update", "--payload", self.path, "--number", 42)
        self.assertEqual(code, 1)
        self.assertEqual(self.fake.calls, [])

    def test_denied_write_exits_3_with_the_saved_payload_path(self):
        self.fake.routes.insert(0, ["issues/42 --method PATCH", "", 1,
                                    "gh: Resource not accessible by integration (HTTP 403)"])
        code, out = self.run_op("update", "--payload", self.path, "--number", 42, "--confirm")
        self.assertEqual(code, 3)
        self.assertIn(self.path, out["message"])

    def test_a_missing_issue_is_a_tracker_error(self):
        self.fake.routes.insert(0, ["repos/example-org/widgets/issues/42", "", 1, "HTTP 404: Not Found"])
        code, out = self.run_op("update", "--payload", self.path, "--number", 42, "--confirm")
        self.assertEqual(code, 2)
        self.assertIn("Updating", out["error"])
        self.assertEqual(self.patches(), [])


class PostTests(AdapterCase):
    """`post` runs detect, build, create, set-fields, link and comment in order."""

    def setUp(self):
        super().setUp()
        self.template = self.routed_template()
        self.draft = self.write("draft.json", fixture("draft-routed.json"))
        self.issue = json.loads(Path(self.payload()).read_text(encoding="utf-8"))["issue"]
        f = self.fake
        f.on("repos/example-org/widgets/issue-types", json.dumps(fixture("issue-types.json")))
        f.on("--paginate", "bug\ndocs\n")
        f.on("issues --method POST", self.api_response(self.issue))
        f.on("project field-list", fixture("project-field-list.json"))
        f.on("project view", {"id": "PVT_placeholder"})
        f.on("project item-add", {"id": "ITEM1"})
        f.on("project item-edit", "")
        f.on("api graphql", fixture("graphql-board.json"))
        f.on("auth status", "ok")

    def routes_for_detect(self):
        # Last on purpose: its needle is a prefix of every repo call.
        self.fake.on("repos/example-org/widgets", {"visibility": "private", "has_issues": True,
                                                    "permissions": {"push": True}})

    def post(self, *extra, confirm=True):
        argv = ["post", "--template", self.template, "--draft", self.draft, *extra]
        return self.run_op(*argv, *(["--confirm"] if confirm else []))

    def ops(self, out):
        return [step["op"] for step in out["steps"]]

    def test_every_step_runs_once_in_order_and_the_payload_is_saved(self):
        self.routes_for_detect()
        code, out = self.post()
        self.assertEqual((code, out["status"], out["key"]), (0, "VERIFIED", 42), out)
        self.assertEqual(self.ops(out), ["build", "detect", "create", "set-fields"])
        self.assertEqual(out["remaining"], [])
        self.assertTrue(Path(out["payload"]).is_file())
        self.assertEqual(len(self.fake.seen("issues --method POST")), 1)
        self.assertEqual(len(self.fake.seen("project item-edit")), 3)

    def test_set_fields_names_every_board_field_it_left_blank(self):
        self.routes_for_detect()
        data = fixture("draft-routed.json")
        data["fields"] = {}
        self.draft = self.write("draft.json", data)
        code, out = self.post()
        self.assertEqual(code, 0, out)
        message = next(s for s in out["steps"] if s["op"] == "set-fields")["message"]
        self.assertIn("Left blank on the board", message)

    def test_links_and_the_estimate_comment_run_when_the_draft_has_them(self):
        self.routes_for_detect()
        data = fixture("draft-routed.json")
        data["links"] = [{"kind": "blocks", "direction": "inward", "target": "41"}]
        self.draft = self.write("draft.json", data)
        comment = self.tmp / "estimate.md"
        comment.write_text("Estimate set by a person.\n", encoding="utf-8")
        f = self.fake
        f.routes.insert(0, ["issues/42/comments --method POST", {
            "id": 9, "html_url": "https://github.com/example-org/widgets/issues/42#c9",
            "body": "Estimate set by a person.\n"}, 0, ""])
        listed = json.dumps([{"number": 41, "repository_url": f"https://api.github.com/repos/{REPO}"}])
        f.routes.insert(1, ["dependencies/blocked_by --method POST", {}, 0, ""])
        f.routes.insert(2, ["issues/42/dependencies/blocked_by", listed, 0, ""])
        f.routes.insert(3, [f"repos/{REPO}/issues/41", {"id": 1041, "number": 41}, 0, ""])
        code, out = self.post("--comment-file", str(comment))
        self.assertEqual((code, out["status"]), (0, "VERIFIED"), out)
        self.assertEqual(self.ops(out), ["build", "detect", "create", "set-fields", "link", "comment"])

    def test_a_failed_create_stops_there_and_is_never_retried(self):
        self.routes_for_detect()
        self.fake.routes.insert(0, ["issues --method POST", "", 1, "connection reset"])
        code, out = self.post()
        self.assertEqual((code, out["status"]), (2, "FAILED"), out)
        self.assertEqual(self.ops(out), ["build", "detect", "create"])
        self.assertEqual(out["remaining"], ["set-fields", "link", "comment"])
        self.assertEqual(len(self.fake.seen("issues --method POST")), 1)
        self.assertEqual(self.fake.seen("project item-edit"), [])
        self.assertIn("duplicates", out["steps"][-1]["error"])

    def test_a_mangled_body_is_repaired_and_the_rest_still_runs(self):
        self.routes_for_detect()
        mangled = self.api_response(self.issue, body="@C:/scratch/body.md")
        self.fake.routes.insert(0, ["issues --method POST", mangled, 0, ""])
        self.fake.routes.insert(1, ["issues/42 --method PATCH", self.api_response(self.issue), 0, ""])
        code, out = self.post()
        self.assertEqual((code, out["status"]), (0, "REPAIRED"), out)
        self.assertEqual(self.ops(out)[-2:], ["create", "set-fields"])

    def test_an_invalid_draft_sends_nothing(self):
        self.routes_for_detect()
        data = fixture("draft-routed.json")
        data["sections"] = {}
        self.draft = self.write("draft.json", data)
        self.fake.calls.clear()
        code, out = self.post()
        self.assertEqual((code, out["status"]), (1, "FAILED"), out)
        self.assertEqual(self.ops(out), ["build"])
        self.assertEqual(self.fake.seen("--method POST"), [])
        self.assertIn("create", out["remaining"])

    def test_a_repo_without_issues_stops_before_the_create(self):
        self.fake.routes.insert(0, ["auth status", "ok", 0, ""])
        self.fake.on("repos/example-org/widgets", {"visibility": "private", "has_issues": False})
        code, out = self.post()
        self.assertEqual(code, 4, out)
        self.assertEqual(self.ops(out), ["build", "detect"])
        self.assertEqual(self.fake.seen("--method POST"), [])

    def test_a_denied_create_exits_3(self):
        self.routes_for_detect()
        self.fake.routes.insert(0, ["issues --method POST", "", 1,
                                    "gh: Resource not accessible by integration (HTTP 403)"])
        code, out = self.post()
        self.assertEqual(code, 3, out)
        self.assertEqual(self.ops(out), ["build", "detect", "create"])

    def test_no_write_without_confirm(self):
        self.fake.calls.clear()
        code, _ = self.post(confirm=False)
        self.assertEqual(code, 1)
        self.assertEqual(self.fake.calls, [])
