"""Tests for batch references (`@batch:<subfolder>`): one create-issue batch run
posting a new parent and its children, each child naming the parent before it
has a number.

No network, no real `gh` and no real Jira: the GitHub fake and test case come
from tickets/tests/test_github_adapter.py, the Jira ones from this folder's
test_jira_adapter.py. Run from the repo root:

    python -m unittest discover -s tickets/scripts/tests -v
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import jira_adapter as ja
import ticket_core as core

_spec = importlib.util.spec_from_file_location("github_adapter_cases",
                                               HERE.parent.parent / "tests" / "test_github_adapter.py")
_cases = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_cases)
REPO, AdapterCase, fixture = _cases.REPO, _cases.AdapterCase, _cases.fixture

_jspec = importlib.util.spec_from_file_location("jira_adapter_cases", HERE / "test_jira_adapter.py")
_jcases = importlib.util.module_from_spec(_jspec)
_jspec.loader.exec_module(_jcases)


def write_draft(run: Path, name: str, draft: dict) -> Path:
    folder = run / name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "draft.json"
    path.write_text(json.dumps(draft), encoding="utf-8")
    return path


def child_of(base: dict, ref: str = "@batch:design", **over) -> dict:
    draft = json.loads(json.dumps(base))
    draft["title"] = "Add the export retry"
    draft["parent"] = ref
    draft["sections"]["Context"] = f"Part of {ref}; see it for the design."
    draft.update(over)
    return draft


class CoreTests(unittest.TestCase):
    """check, resolve and render in ticket_core, with no tracker."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run = Path(self.tmp.name)
        self.base = fixture("draft-routed.json")
        resolved = _cases.ticket_template.resolve("github", _cases.ROOT, None, str(_cases.FIX / "routed.toml"))
        self.template = resolved.get("template", resolved)
        write_draft(self.run, "design", {**self.base, "title": "Redesign the export job"})

    def check(self, path: Path) -> list[str]:
        errors, _ = core.check_draft(self.template, core.load_json(str(path)), path.parent)
        return errors

    def test_a_reference_to_an_existing_sibling_passes_check(self):
        child = write_draft(self.run, "retry", child_of(self.base))
        self.assertEqual(self.check(child), [])

    def test_check_rejects_a_reference_to_a_missing_subfolder(self):
        child = write_draft(self.run, "retry", child_of(self.base, "@batch:nowhere"))
        errors = self.check(child)
        self.assertTrue(errors)
        self.assertTrue(all("nowhere" in e for e in errors), errors)
        self.assertEqual(len(errors), 2, errors)  # the parent and the body text
        self.assertTrue(any(e.startswith("parent:") for e in errors), errors)

    def test_check_rejects_a_reference_to_its_own_folder_and_a_malformed_one(self):
        own = write_draft(self.run, "retry", child_of(self.base, "@batch:retry"))
        self.assertTrue(any("own folder" in e for e in self.check(own)))
        bad = write_draft(self.run, "retry", child_of(self.base, "@batch:design/../x"))
        self.assertTrue(any("whole value" in e for e in self.check(bad)))

    def test_check_rejects_a_cycle(self):
        write_draft(self.run, "design", {**self.base, "parent": "@batch:retry"})
        child = write_draft(self.run, "retry", child_of(self.base))
        self.assertTrue(any("leads back" in e for e in self.check(child)), self.check(child))

    def test_one_batch_holds_two_parents_their_children_and_a_standalone_ticket(self):
        write_draft(self.run, "audit", {**self.base, "title": "Redesign the audit log"})
        children = {"retry": write_draft(self.run, "retry", child_of(self.base)),
                    "rotate": write_draft(self.run, "rotate",
                                          child_of(self.base, "@batch:audit", title="Rotate the audit log"))}
        alone = write_draft(self.run, "typo", {**self.base, "title": "Fix the typo in the export help"})
        works = [self.run / n for n in ("design", "audit", "retry", "rotate", "typo")]
        for work in works:
            self.assertEqual(self.check(work / "draft.json"), [], work.name)

        prompt, errors = core.batch_review_prompt(self.template, works)
        self.assertEqual(errors, [])
        self.assertEqual(prompt.count("Review file: `"), 5)

        # Only the first parent is posted: its child resolves, the other parent's child waits.
        core.record_posted(self.run / "design", "57", repo=REPO)
        resolved, pending, errors = core.resolve_batch(core.load_json(str(children["retry"])),
                                                       children["retry"].parent, "github", REPO)
        self.assertEqual((resolved["parent"], pending, errors), ("57", [], []))
        _, pending, errors = core.resolve_batch(core.load_json(str(children["rotate"])),
                                                children["rotate"].parent, "github", REPO)
        self.assertEqual((pending, errors), (["audit"], []))
        # A standalone ticket references no sibling and never waits.
        _, pending, errors = core.resolve_batch(core.load_json(str(alone)), alone.parent, "github", REPO)
        self.assertEqual((pending, errors), ([], []))

    def test_check_without_the_draft_folder_cannot_accept_a_reference(self):
        errors, _ = core.check_draft(self.template, child_of(self.base))
        self.assertTrue(any("draft's folder" in e for e in errors), errors)

    def test_a_plain_number_is_untouched(self):
        draft = {**self.base, "parent": "17", "links": [{"kind": "relates", "target": "41"}]}
        path = write_draft(self.run, "plain", draft)
        self.assertEqual(self.check(path), [])
        resolved, pending, errors = core.resolve_batch(draft, path.parent, "github", REPO)
        self.assertEqual((resolved, pending, errors), (draft, [], []))

    def test_resolution_reads_the_record_file(self):
        child = child_of(self.base, links=[{"kind": "blocks", "direction": "inward",
                                            "target": "@batch:design"}])
        path = write_draft(self.run, "retry", child)
        core.record_posted(self.run / "design", 57, f"https://github.com/{REPO}/issues/57", REPO)
        resolved, pending, errors = core.resolve_batch(child, path.parent, "github", REPO)
        self.assertEqual((pending, errors), ([], []))
        self.assertEqual(resolved["parent"], "57")
        self.assertEqual(resolved["links"][0]["target"], "57")
        self.assertEqual(resolved["sections"]["Context"], "Part of #57; see it for the design.")
        self.assertEqual(child["parent"], "@batch:design")  # the draft itself is not changed

    def test_a_sibling_in_another_repo_is_named_with_its_repo(self):
        child = child_of(self.base, parent=None,
                         links=[{"kind": "relates", "target": "@batch:design"}])
        path = write_draft(self.run, "retry", child)
        core.record_posted(self.run / "design", 8, None, "example-org/other")
        resolved, _, errors = core.resolve_batch(child, path.parent, "github", REPO)
        self.assertEqual(errors, [])
        self.assertEqual(resolved["links"][0]["target"], "example-org/other#8")
        self.assertIn("example-org/other#8", resolved["sections"]["Context"])

    def test_before_the_post_the_preview_shows_the_new_title_and_lists_it_pending(self):
        path = write_draft(self.run, "retry", child_of(self.base))
        resolved, pending, errors = core.resolve_batch(core.load_json(str(path)), path.parent, "github", REPO)
        self.assertEqual((pending, errors), (["design"], []))
        self.assertEqual(resolved["parent"], "@batch:design")
        self.assertIn("new: Redesign the export job", resolved["sections"]["Context"])

    def test_render_cli_shows_the_reference_in_plain_words(self):
        import contextlib
        import io
        template = self.run / "template.json"
        template.write_text(json.dumps(self.template), encoding="utf-8")
        path = write_draft(self.run, "retry", child_of(self.base))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = core.main(["render", "--template", str(template), str(path)])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("new: Redesign the export job", buf.getvalue())
        self.assertNotIn("@batch:", buf.getvalue())


class GitHubPostTests(AdapterCase):
    """`post` refuses a child until its parent is posted, then resolves it."""

    def setUp(self):
        super().setUp()
        self.template = self.routed_template()
        self.run_dir = self.tmp / "run"
        self.base = fixture("draft-routed.json")
        self.parent_draft = write_draft(self.run_dir, "design", {**self.base, "title": "Redesign the export job"})
        self.child_draft = write_draft(self.run_dir, "retry", child_of(self.base))
        f = self.fake
        f.on("repos/example-org/widgets/issue-types", json.dumps(fixture("issue-types.json")))
        f.on("--paginate", "bug\ndocs\n")
        f.on("issues --method POST", self.created)
        f.on("project field-list", fixture("project-field-list.json"))
        f.on("project view", {"id": "PVT_placeholder"})
        f.on("project item-add", {"id": "ITEM1"})
        f.on("project item-edit", "")
        f.on("api graphql", fixture("graphql-board.json"))
        f.on("auth status", "ok")
        self.numbers = iter([57, 58])

    def created(self, args, input_text):
        issue = json.loads(input_text)
        return self.api_response(issue, next(self.numbers))

    def routes_for_detect(self):
        self.fake.on("repos/example-org/widgets", {"visibility": "private", "has_issues": True,
                                                    "permissions": {"push": True}})

    def post(self, draft: Path):
        return self.run_op("post", "--template", self.template, "--draft", draft, "--confirm")

    def test_refusal_when_the_referenced_ticket_is_not_posted(self):
        self.routes_for_detect()
        code, out = self.post(self.child_draft)
        self.assertEqual((code, out["status"]), (1, "FAILED"), out)
        self.assertIn("post the draft in design/ first", out["message"])
        self.assertEqual(self.fake.seen("issues --method POST"), [])
        self.assertEqual(out["remaining"], ["create", "set-fields", "link", "comment"])

    def test_create_refuses_a_payload_that_still_has_a_pending_reference(self):
        code, built = self.run_op("build", "--template", self.template, "--draft", self.child_draft)
        self.assertEqual((code, built["batch_pending"]), (0, ["design"]), built)
        self.assertTrue(any("waits on design" in w for w in built["warnings"]))
        built.pop("warnings", None)
        payload = self.write("payload.json", built)
        code, out = self.run_op("create", "--payload", payload, "--confirm")
        self.assertEqual(code, 1, out)
        self.assertIn("not posted yet", out["error"])
        self.assertEqual(self.fake.seen("issues --method POST"), [])

    def test_the_parent_posts_first_then_the_child_becomes_its_sub_issue(self):
        self.routes_for_detect()
        code, out = self.post(self.parent_draft)
        self.assertEqual((code, out["key"]), (0, 57), out)
        record = json.loads((self.parent_draft.parent / "posted.json").read_text(encoding="utf-8"))
        self.assertEqual((record["key"], record["repo"]), ("57", REPO))

        f = self.fake
        f.routes.insert(0, ["issues/57/sub_issues --method POST", {}, 0, ""])
        f.routes.insert(1, [f"repos/{REPO}/issues/58", {"id": 1058, "number": 58}, 0, ""])
        code, out = self.post(self.child_draft)
        self.assertEqual((code, out["status"], out["key"]), (0, "VERIFIED", 58), out)
        self.assertEqual([s["op"] for s in out["steps"]], ["build", "detect", "create", "set-fields", "link"])
        creates = [c for c in self.fake.seen("issues --method POST") if "sub_issues" not in " ".join(c[0])]
        posted_body = json.loads(creates[-1][1])["body"]
        self.assertIn("Part of #57; see it for the design.", posted_body)
        self.assertNotIn("@batch:", posted_body)
        sub = self.fake.seen("issues/57/sub_issues --method POST")
        self.assertEqual(len(sub), 1)
        self.assertEqual(json.loads(sub[0][1]), {"sub_issue_id": 1058})
        # The child's own draft still names its sibling, not a number.
        self.assertEqual(core.load_json(str(self.child_draft))["parent"], "@batch:design")


class JiraBuildTests(_jcases.AdapterCase):
    """The Jira build resolves a posted sibling and refuses one not posted."""

    def setUp(self):
        super().setUp()
        self.batch = self.dir / "batch"
        base = _jcases.fixture("draft-valid.json")
        write_draft(self.batch, "design", {**base, "title": "Redesign the export job", "parent": None})
        self.child = write_draft(self.batch, "retry", child_of(base))

    def build(self):
        return _jcases.run_cli("build", "--ticket", self.child, "--template", self.template_path,
                               "--env", self.env_path, "--run", self.run_dir)

    def test_a_sibling_not_posted_stops_the_build(self):
        code, body = self.build()
        self.assertEqual((code, body["batch_pending"]), (ja.EXIT_INVALID, ["design"]), body)
        self.assertFalse((self.run_dir / "payload.json").exists())

    def test_a_posted_sibling_becomes_its_key(self):
        core.record_posted(self.batch / "design", "ABC-150")
        code, body = self.build()
        self.assertEqual(code, ja.EXIT_OK, body)
        payload = json.loads((self.run_dir / "payload.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["expected"]["parent"], "ABC-150")
        self.assertIn("Part of ABC-150;", payload["expected"]["body"])
        self.assertEqual(payload["draft_dir"], str(self.child.parent.resolve()))


if __name__ == "__main__":
    unittest.main()
