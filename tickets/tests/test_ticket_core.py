"""Script tests for ticket_core.py's review filter.

No network: the template carries a guarded select field, built inline. Run from anywhere:

    python -m unittest discover -s tickets/tests -v
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import ticket_core
import ticket_template

TEMPLATE, _ = ticket_template.validate_template("default", "jira")
TEMPLATE["fields"] = {
    "regulated_review": {"id": "customfield_00001", "kind": "select", "values": {"Yes": "1", "No": "2"},
                   "default": "unset", "confirm_values": ["Yes"],
                   "ask_when": "the work stores, transmits or processes cardholder data"},
}


class GuardedQuestion(unittest.TestCase):
    def test_question_quotes_ask_when_as_a_condition(self):
        raw = json.dumps([{"check": "guarded-field", "severity": "gap", "where": "Context",
                           "finding": "Regulated data is mentioned.", "question": "Is it Yes?",
                           "field": "regulated_review"}])
        out = ticket_core.review_filter(TEMPLATE, raw)
        q = out["questions"][0]
        self.assertEqual(q["severity"], "blocker")
        self.assertEqual(q["question"],
                         "Is this the case here: the work stores, transmits or processes cardholder "
                         "data? The regulated review field stays unset unless you choose a value.")


DRAFT = {"tracker": "jira", "target": {"site": "x", "project": "K"}, "type": "Story",
         "title": "List every server", "sections": {"Context": "- why", "Acceptance Criteria": "1. done"},
         "draft_notes": {"kind": "build"}}


class ReviewPrompt(unittest.TestCase):
    def test_source_is_quoted_for_the_fidelity_check(self):
        out = ticket_core.review_prompt(TEMPLATE, DRAFT, None, "Produce BackupFailureAudit evidence.")
        self.assertIn("## Source material", out)
        self.assertIn("````text\nProduce BackupFailureAudit evidence.\n````", out)

    def test_a_choice_the_source_states_is_not_questioned(self):
        for text in (ticket_core.review_prompt(TEMPLATE, DRAFT, None, "Use managed identity."),
                     ticket_core.review_prompt(TEMPLATE, DRAFT, None, findings="- it is so (source: a.yml)")):
            self.assertRegex(text, r"leave out an `unsourced-decision`")

    def test_split_siblings_reach_the_reviewer(self):
        out = ticket_core.review_prompt(TEMPLATE, DRAFT, None, "Inventory, vaults and alerts.",
                                        ["Alert on failed backups"])
        self.assertIn("## Other tickets drafted from the same source", out)
        self.assertIn("- Alert on failed backups", out)
        self.assertNotIn("same source",
                         ticket_core.review_prompt(TEMPLATE, DRAFT, None, None, ["Alert on failed backups"]))

    def test_no_source_says_to_skip_the_check(self):
        out = ticket_core.review_prompt(TEMPLATE, DRAFT, None)
        self.assertIn("None given: skip the `source-fidelity` check.", out)

    def test_references_reach_the_reviewer_as_text(self):
        t = dict(TEMPLATE, review={"references": [
            {"name": "Team standards", "url": "https://example.com/s", "covers": "backups, access",
             "points": ["Split standard-setting from implementation"]}]})
        out = ticket_core.review_prompt(t, DRAFT, None)
        self.assertIn("- [Team standards](https://example.com/s) covers: backups, access\n"
                      "  - Split standard-setting from implementation", out)

    def test_a_reference_needs_name_url_and_covers(self):
        errors: list[str] = []
        ticket_template.check_semantics({"review": {"references": [{"name": "x"}]}}, errors, base=False)
        self.assertIn("review.references[0].url: required", errors)
        self.assertIn("review.references[0].covers: required", errors)

    def test_new_checks_carry_rubric_severity(self):
        severities = ticket_core.rubric_severities()
        self.assertEqual(severities["source-fidelity"], "gap")
        self.assertEqual(severities["unsourced-decision"], "gap")

    def test_a_finding_quotes_the_line_it_is_about(self):
        self.assertIn('"quote": "', ticket_core.review_prompt(TEMPLATE, DRAFT, None))
        self.assertIn('"quote": "', ticket_core.batch_review_prompt(TEMPLATE, [])[0])
        items = [{"check": "why", "severity": "gap", "where": "Context", "quote": "- why", "finding": "f",
                  "question": "q"},
                 {"check": "scope", "severity": "gap", "where": "Out of scope", "finding": "f", "question": "q"}]
        out = ticket_core.review_filter(TEMPLATE, json.dumps(items))
        self.assertEqual([q.get("quote") for q in out["questions"]], ["- why", None])
        self.assertEqual(out["errors"], [])  # an older reviewer's item without a quote is still asked

    def test_trimming_checks_are_nits_so_they_never_cost_a_question(self):
        severities = ticket_core.rubric_severities()
        self.assertEqual(severities["earns-its-place"], "nit")
        self.assertEqual(severities["how-in-criteria"], "nit")
        items = [{"check": "earns-its-place", "severity": "gap", "where": "Context, bullet 2",
                  "finding": "repeats In plain terms", "question": "Remove it?"}]
        out = ticket_core.review_filter(TEMPLATE, json.dumps(items))
        self.assertEqual(out["questions"], [])
        self.assertEqual([n["check"] for n in out["nits"]], ["earns-its-place"])

    def test_every_gap_reaches_the_user_past_max_questions(self):
        checks = ["why", "scope", "size", "dependencies", "action", "title", "source-fidelity"]
        items = [{"check": c, "severity": "gap", "where": "w", "finding": "f", "question": "q"} for c in checks]
        items.append({"check": "measurable-ac", "severity": "blocker", "where": "AC", "finding": "f",
                      "question": "q"})
        out = ticket_core.review_filter(dict(TEMPLATE, review={"max_questions": 2}), json.dumps(items))
        self.assertEqual([q["check"] for q in out["questions"]], ["measurable-ac", *checks])
        self.assertEqual(out["gaps_dropped"], [])  # the effort log still reads the key

    def test_the_reviewer_is_told_of_no_question_limit(self):
        for prompt in (ticket_core.review_prompt(TEMPLATE, DRAFT, None),
                       ticket_core.batch_review_prompt(TEMPLATE, [])[0]):
            self.assertNotIn("blocker or gap items", prompt)
            self.assertNotIn("max_questions` never", prompt)
            self.assertNotIn("**Always asked**", prompt)


class Findings(unittest.TestCase):
    """findings.md: what the asking session already established reaches the reviewer."""

    FACT = "- the report runs nightly (source: jobs/report.yml)"

    def test_findings_reach_the_fidelity_check_without_a_source(self):
        text = ticket_core.review_prompt(TEMPLATE, DRAFT, None, findings=self.FACT)
        self.assertIn("## Findings handed in", text)
        self.assertIn(self.FACT, text)
        self.assertNotIn("skip the `source-fidelity` check", text)

    def test_findings_sit_beside_the_source(self):
        text = ticket_core.review_prompt(TEMPLATE, DRAFT, None, "The ask itself.", findings=self.FACT)
        self.assertLess(text.index("The ask itself."), text.index(self.FACT))

    def test_no_findings_leaves_the_prompt_unchanged(self):
        for source in (None, "The ask itself."):
            without = ticket_core.review_prompt(TEMPLATE, DRAFT, None, source)
            self.assertNotIn("## Findings handed in", without)
            self.assertEqual(without, ticket_core.review_prompt(TEMPLATE, DRAFT, None, source, findings=" \n"))

    def test_siblings_are_named_when_only_findings_were_split(self):
        text = ticket_core.review_prompt(TEMPLATE, DRAFT, None, None, ["Other ticket"], self.FACT)
        self.assertIn("- Other ticket", text)

    def test_prepare_batch_and_cli_read_findings_beside_the_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp, "d0")
            work.mkdir()
            draft = dict(DRAFT, sections={s["title"]: "1. It is listed." for s in TEMPLATE["body"]["sections"]
                                          if s.get("required")})
            Path(work, "draft.json").write_text(json.dumps(draft), encoding="utf-8")
            Path(work, "template.json").write_text(json.dumps(TEMPLATE), encoding="utf-8")
            Path(work, "findings.md").write_text(self.FACT, encoding="utf-8")
            out = ticket_core.prepare(work, "jira", Path(tmp))
            self.assertTrue(out["check"]["ok"], out["check"])
            self.assertIn(self.FACT, Path(out["review_prompt"]).read_text(encoding="utf-8"))
            prompt, errors = ticket_core.batch_review_prompt(TEMPLATE, [work])
            self.assertEqual(errors, [])
            self.assertIn("### Findings handed in", prompt)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = ticket_core.main(["review-prompt", "--template", str(work / "template.json"),
                                       "--findings", str(work / "findings.md"), str(work / "draft.json")])
            self.assertEqual(rc, 0)
            self.assertIn(self.FACT, buf.getvalue())


class SectionShape(unittest.TestCase):
    """Maintainer feedback in S7: numbered criteria, and an AI prompt that opens with a model/effort."""

    def errors(self, t: dict, sections: dict) -> list[str]:
        return ticket_core.check_draft(t, dict(DRAFT, sections=dict(sections, **{"In plain terms": "Why."})))[0]

    def test_bulleted_acceptance_criteria_are_an_error(self):
        errs = self.errors(TEMPLATE, {"Context": "- why", "Acceptance Criteria": "- done\n- tested"})
        self.assertIn("sections.Acceptance Criteria: must be a numbered list (1. 2. 3.), not bullets", errs)

    def test_numbered_criteria_with_nested_bullets_pass(self):
        errs = self.errors(TEMPLATE, {"Context": "- why", "Acceptance Criteria": "1. done\n   - detail\n2. tested"})
        self.assertEqual(errs, [])

    def test_ai_prompt_must_open_with_model_and_effort_when_required(self):
        t = json.loads(json.dumps(TEMPLATE))
        t["body"]["ai_prompt"] = {"requires": ["effort", "verification"]}
        base = {"Context": "- why", "Acceptance Criteria": "1. done"}
        errs = self.errors(t, dict(base, **{"AI prompt": "Do the thing. Verify by running it."}))
        self.assertIn("sections.AI prompt: must open with a 'Proposed model/effort: <tier>' line", errs)
        ok = dict(base, **{"AI prompt": "**Proposed model/effort:** sonnet-med\n\nDo the thing. Verify it."})
        self.assertEqual(self.errors(t, ok), [])



class AiPromptOf(unittest.TestCase):
    def test_finds_the_prompt_case_insensitively_and_ignores_an_empty_one(self):
        t = {"body": {"sections": [{"title": "Agent brief", "kind": "ai_prompt"}]}}
        self.assertEqual(ticket_core.ai_prompt_of(t, {"agent brief": "  Do it.\n"}), ("agent brief", "Do it."))
        self.assertEqual(ticket_core.ai_prompt_of(t, {"AI prompt": "Do it."}), ("AI prompt", "Do it."))
        self.assertEqual(ticket_core.ai_prompt_of(t, {"Agent brief": " \n", "AI prompt": "Fallback."}),
                         ("AI prompt", "Fallback."))
        self.assertEqual(ticket_core.ai_prompt_of(t, {"AI prompt": " "}), (None, None))
        self.assertEqual(ticket_core.ai_prompt_of({}, {}), (None, None))


class EstimateCeiling(unittest.TestCase):
    """The ceiling is checked here, so every tracker's draft is held to it."""

    def errors(self, t: dict, value) -> list[str]:
        draft = dict(DRAFT, tracker=t["tracker"], type=t["types"]["default"], sections=dict(DRAFT["sections"], **{"In plain terms": "Why."}),
                     estimate={"kind": t["estimate"]["kind"], "value": value})
        return ticket_core.check_draft(t, draft)[0]

    def template(self, tracker: str) -> dict:
        t, _ = ticket_template.validate_template("default", tracker)
        t["estimate"].pop("split_above", None)
        t["estimate"]["ceiling"] = t["estimate"]["scale"][2]
        return t

    def test_a_value_above_the_ceiling_fails_for_every_tracker(self):
        for tracker in ("github", "jira"):
            t = self.template(tracker)
            above = t["estimate"]["scale"][3]
            self.assertEqual(self.errors(t, above), [
                f"estimate.value: {above!r} is above the ceiling ({t['estimate']['ceiling']!r}); "
                "propose a split instead"], tracker)

    def test_a_value_at_the_ceiling_passes(self):
        for tracker in ("github", "jira"):
            t = self.template(tracker)
            self.assertEqual(self.errors(t, t["estimate"]["ceiling"]), [], tracker)


class AlwaysLabels(unittest.TestCase):
    """S7: the AI-drafted marker moved from a body footer to a label on every ticket."""

    def test_template_labels_are_added_once_after_the_drafts(self):
        t = {"labels": {"allowed": ["security"], "always": ["ai-written"]}}
        self.assertEqual(ticket_core.effective_labels(t, {"labels": ["security"]}), ["security", "ai-written"])
        self.assertEqual(ticket_core.effective_labels(t, {"labels": ["ai-written"]}), ["ai-written"])
        self.assertEqual(ticket_core.effective_labels({}, {}), [])

    def test_an_always_label_is_outside_the_closed_list_check(self):
        t = json.loads(json.dumps(TEMPLATE))
        t["labels"] = {"allowed": ["security"], "always": ["ai-written"]}
        d = dict(DRAFT, sections={"In plain terms": "Why.", "Context": "- why", "Acceptance Criteria": "1. done"})
        self.assertEqual(ticket_core.check_draft(t, d)[0], [])


class CodeWrap(unittest.TestCase):
    """A team's AI prompt can render in a code block; the draft holds it plain."""

    def test_wrapped_section_renders_fenced_and_refuses_a_hand_fence(self):
        t = json.loads(json.dumps(TEMPLATE))
        for s in t["body"]["sections"]:
            if s.get("kind") == "ai_prompt":
                s["wrap"] = "code"
        base = {"In plain terms": "Why.", "Context": "- why", "Acceptance Criteria": "1. done"}
        d = dict(DRAFT, sections=dict(base, **{"AI prompt": "Do it. Verify it."}))
        self.assertIn("## AI prompt\n\n```\nDo it. Verify it.\n```", ticket_core.render_body(t, d))
        fenced = dict(DRAFT, sections=dict(base, **{"AI prompt": "```\nDo it.\n```"}))
        self.assertIn("sections.AI prompt: write it without a code fence; the template adds one",
                      ticket_core.check_draft(t, fenced)[0])


class SectionIcon(unittest.TestCase):
    """A team's headings can carry an emoji; drafts and parsers keep the plain title."""

    def test_icon_renders_before_the_title(self):
        t = json.loads(json.dumps(TEMPLATE))
        for s in t["body"]["sections"]:
            if s["title"] == "Context":
                s["icon"] = "\U0001F4DA"
        d = dict(DRAFT, sections={"In plain terms": "Why.", "Context": "- why", "Acceptance Criteria": "1. done"})
        self.assertIn("## \U0001F4DA Context\n\n- why", ticket_core.render_body(t, d))
        self.assertEqual(ticket_core.check_draft(t, d)[0], [])

    def test_strip_icon_drops_only_a_symbol_word(self):
        self.assertEqual(ticket_core.strip_icon("ℹ️ In plain terms"), "In plain terms")
        self.assertEqual(ticket_core.strip_icon("\U0001F916 AI prompt"), "AI prompt")
        self.assertEqual(ticket_core.strip_icon("✅ Acceptance Criteria"), "Acceptance Criteria")
        self.assertEqual(ticket_core.strip_icon("Context"), "Context")
        self.assertEqual(ticket_core.strip_icon("État actuel"), "État actuel")
        self.assertEqual(ticket_core.strip_icon("\U0001F6AB"), "\U0001F6AB")

    def test_both_parsers_key_sections_by_plain_title(self):
        import github_adapter
        import jira_adapter
        body = "## ℹ️ In plain terms\n\nWhy.\n\n## \U0001F916 AI prompt\n\n```\nDo it.\n```\n"
        for parse in (jira_adapter.parse_sections, github_adapter.parse_sections):
            out = parse(body, 2)
            self.assertEqual(list(out), ["In plain terms", "AI prompt"])



class InvestigatedFields(unittest.TestCase):
    """A field marked set_only_if is proposed by the session and set only after an
    investigation; a delegated drafter's reading counts, through draft_notes.read."""

    def template(self) -> dict:
        t, _ = ticket_template.validate_template("default", "github")
        t["fields"] = {"effort": {"id": "Effort", "kind": "select", "values": {"low": "low", "high": "high"},
                                  "default": "unset", "set_only_if": "investigated",
                                  "guidance": "the tier that finishes the AI prompt"}}
        return t

    def draft(self, **notes) -> dict:
        return dict(DRAFT, tracker="github", target={"repo": "o/r"}, fields={"effort": "high"},
                    draft_notes=notes)

    def test_read_list_makes_the_work_investigated(self):
        self.assertTrue(ticket_core.investigated(self.draft(read=["src/app.py"])))
        self.assertFalse(ticket_core.investigated(self.draft(investigated=False)))

    def test_estimate_counts_the_drafts_reading_and_lists_proposed_fields(self):
        t = self.template()
        out = ticket_core.estimate(t, {"value": t["estimate"]["scale"][1], "investigated": False},
                                   self.draft(read=["src/app.py"]))
        self.assertTrue(out["set"])
        self.assertTrue(out["investigated"])
        self.assertEqual(out["proposed_fields"]["effort"]["value"], "high")
        self.assertEqual(out["proposed_fields"]["effort"]["guidance"], "the tier that finishes the AI prompt")

    def test_read_must_be_a_list_of_names(self):
        errors, _ = ticket_core.check_draft(self.template(), self.draft(read="src/app.py"))
        self.assertIn("draft_notes.read: must be a list of the files, paths or systems read", errors)

    def test_a_field_cannot_be_both_guarded_and_proposed(self):
        t = self.template()
        t["fields"]["effort"].update(confirm_values=["high"], ask_when="always")
        errors: list[str] = []
        ticket_template.check_semantics(t, errors, base=False)
        self.assertTrue(any(e.startswith("fields.effort.set_only_if:") for e in errors), errors)


class TicketKind(unittest.TestCase):
    """Every ticket is a build, a spike or a decide ticket (issue 519): the title
    tag matches the kind, and a build ticket has no open choice."""

    CHOICE = "Whether old exports are deleted or kept"

    def draft(self, title: str, **notes) -> dict:
        d = json.loads(json.dumps(DRAFT))
        d["title"], d["draft_notes"] = title, notes
        d["sections"]["In plain terms"] = "Every server is listed."
        return d

    def errors(self, title: str, template: dict = TEMPLATE, **notes) -> list[str]:
        return ticket_core.check_draft(template, self.draft(title, **notes))[0]

    def test_a_kind_is_required_and_is_one_of_three(self):
        for notes in ({}, {"kind": "poc"}, {"kind": None}, {"kind": ["build"]}):
            errs = self.errors("List every server", **notes)
            self.assertEqual(len(errs), 1, errs)
            self.assertTrue(errs[0].startswith("draft_notes.kind: must be one of ['build', 'spike', 'decide']"), errs)

    def test_each_kind_passes_with_its_own_title(self):
        self.assertEqual(self.errors("List every server", kind="build"), [])
        self.assertEqual(self.errors("[Spike] Try the bulk export", kind="spike"), [])
        self.assertEqual(self.errors("[Decide] Choose where exports are kept", kind="decide"), [])

    def test_a_spike_or_decide_ticket_needs_its_tag_at_the_start(self):
        for title in ("Try the bulk export", "Try the bulk export [Spike]"):
            self.assertEqual(self.errors(title, kind="spike"), ["title: a spike ticket opens with [Spike]"])
        self.assertEqual(self.errors("[Spike] Choose a store", kind="decide"),
                         ["title: [Spike] is for a spike ticket, and this one is a decide ticket",
                          "title: a decide ticket opens with [Decide]"])

    def test_a_build_ticket_refuses_both_tags(self):
        self.assertEqual(self.errors("[Spike] List every server", kind="build"),
                         ["title: [Spike] is for a spike ticket, and this one is a build ticket"])
        self.assertEqual(self.errors("[infra] [decide] List every server", kind="build"),
                         ["title: [Decide] is for a decide ticket, and this one is a build ticket"])

    def test_the_tag_follows_a_prefix_the_template_requires(self):
        t = json.loads(json.dumps(TEMPLATE))
        t["title"]["prefix_one_of"] = ["[infra]", "app: "]
        for title in ("[infra] [Spike] Try the bulk export", "app: [Spike] Try the bulk export"):
            self.assertEqual(self.errors(title, t, kind="spike"), [])
        self.assertEqual(self.errors("app: Try the bulk export", t, kind="spike"),
                         ["title: a spike ticket opens with [Spike]"])
        self.assertEqual(self.errors("app: [Spike] List every server", t, kind="build"),
                         ["title: [Spike] is for a spike ticket, and this one is a build ticket"])

    def test_a_spike_type_does_not_replace_the_tag(self):
        t = json.loads(json.dumps(TEMPLATE))
        t["types"]["allowed"].append("Spike")
        d = dict(self.draft("Try the bulk export", kind="spike"), type="Spike")
        self.assertEqual(ticket_core.check_draft(t, d)[0], ["title: a spike ticket opens with [Spike]"])

    def test_a_build_ticket_with_an_open_choice_is_refused_and_a_waiver_does_not_help(self):
        errs = self.errors("List every server", kind="build", open_choices=[self.CHOICE],
                           waivers=[f"open-choice: {self.CHOICE}"])
        self.assertEqual(len(errs), 1, errs)
        self.assertIn(self.CHOICE, errs[0])
        self.assertEqual(ticket_core.settled(errs), [])

    def test_open_choices_are_the_work_of_the_other_two_kinds(self):
        for kind, title in (("spike", "[Spike] Try the bulk export"), ("decide", "[Decide] Choose a store")):
            self.assertEqual(self.errors(title, kind=kind, open_choices=[self.CHOICE]), [])

    def test_open_choices_must_be_a_list_of_sentences(self):
        for bad in ("one choice", [""], [3]):
            self.assertEqual(self.errors("List every server", kind="build", open_choices=bad),
                             ["draft_notes.open_choices: must be a list of the choices still open"])

    def test_an_open_choice_can_be_reviewed_and_shown_but_check_still_refuses_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp, "d0")
            work.mkdir()
            draft = work / "draft.json"
            draft.write_text(json.dumps(self.draft("List every server", kind="build", open_choices=[self.CHOICE])),
                             encoding="utf-8")
            template = work / "template.json"
            template.write_text(json.dumps(TEMPLATE), encoding="utf-8")
            out = ticket_core.prepare(work, "jira", Path(tmp))
            self.assertFalse(out["check"]["ok"])
            self.assertIn("questions for the user", out["next"])
            self.assertIn(self.CHOICE, Path(out["review_prompt"]).read_text(encoding="utf-8"))
            self.assertEqual(ticket_core.batch_review_prompt(TEMPLATE, [work])[1], [])
            codes = {}
            for op in ("render", "check"):
                with contextlib.redirect_stdout(io.StringIO()):
                    codes[op] = ticket_core.main([op, "--template", str(template), str(draft)])
            self.assertEqual(codes, {"render": 0, "check": 1})
            # Any other error still stops all of them.
            draft.write_text(json.dumps(self.draft("[Spike] List every server", kind="build",
                                                   open_choices=[self.CHOICE])), encoding="utf-8")
            self.assertNotIn("review_prompt", ticket_core.prepare(work, "jira", Path(tmp)))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ticket_core.main(["render", "--template", str(template), str(draft)]), 1)

    def test_the_reviewer_gets_the_kind_and_an_open_choice_is_a_blocker(self):
        prompt = ticket_core.review_prompt(TEMPLATE, self.draft("[Decide] Choose a store", kind="decide",
                                                                open_choices=[self.CHOICE]), None)
        self.assertIn('"kind": "decide"', prompt)
        self.assertIn(self.CHOICE, prompt)
        self.assertEqual(ticket_core.rubric_severities()["open-choice"], "blocker")


class BatchAndLightReview(unittest.TestCase):
    """Batch filing (issue 358): one reviewer for the batch, light review for a
    child of an already-reviewed design, and a body cap on such children."""

    def single(self, **sections):
        d = json.loads(json.dumps(DRAFT))
        d["sections"].update({"In plain terms": "Every server is listed."}, **sections)
        return d

    def child(self, **sections):
        d = self.single(**sections)
        d["draft_notes"] = {"kind": "build", "light_review": "Handle oversized work (#355)"}
        return d

    def gap_items(self):
        return json.dumps([{"check": c, "severity": "gap", "where": "w", "finding": "f", "question": "q"}
                           for c in ("why", "scope", "size", "dependencies", "action", "plausibility")])

    def test_light_review_note_reaches_the_reviewer_only_for_a_child(self):
        self.assertIn("## Light review", ticket_core.review_prompt(TEMPLATE, self.child(), None))
        self.assertIn("Handle oversized work (#355)", ticket_core.review_prompt(TEMPLATE, self.child(), None))
        self.assertNotIn("## Light review", ticket_core.review_prompt(TEMPLATE, DRAFT, None))

    def test_child_body_over_the_cap_is_an_error_and_a_single_draft_is_not_capped(self):
        long = "- " + "x" * ticket_core.CHILD_BODY_CAP
        errors, _ = ticket_core.check_draft(TEMPLATE, self.child(Context=long))
        self.assertTrue(any(e.startswith("body: ") and "capped" in e for e in errors), errors)
        single = self.single(Context=long)
        self.assertFalse(any(e.startswith("body: ") for e in ticket_core.check_draft(TEMPLATE, single)[0]))
        self.assertEqual(ticket_core.check_draft(TEMPLATE, self.child())[0], [])

    def test_light_review_must_name_the_design(self):
        d = self.child()
        d["draft_notes"]["light_review"] = " "
        self.assertIn("draft_notes.light_review: must name the already-reviewed design this child comes from",
                      ticket_core.check_draft(TEMPLATE, d)[0])

    def test_batch_prompt_loads_the_rubric_once_and_names_each_review_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            works = []
            for i, d in enumerate((self.single(), self.child())):
                w = Path(tmp, f"d{i}")
                w.mkdir()
                Path(w, "draft.json").write_text(json.dumps(d), encoding="utf-8")
                works.append(w)
            Path(works[0], "source.md").write_text("Produce BackupFailureAudit evidence.", encoding="utf-8")
            tpath = Path(tmp, "template.json")
            tpath.write_text(json.dumps(TEMPLATE), encoding="utf-8")
            out = Path(tmp, "batch-review-prompt.md")
            with contextlib.redirect_stdout(io.StringIO()):
                rc = ticket_core.main(["batch-review-prompt", "--template", str(tpath), "--work", str(works[0]),
                                       "--work", str(works[1]), "--out", str(out)])
            self.assertEqual(rc, 0)
            text = out.read_text(encoding="utf-8")
        self.assertEqual(text.count("# Gap-review rubric"), 1)
        self.assertEqual(text.count("## Resolved template"), 1)
        self.assertIn("batch of 2 draft tickets", text)
        for w in works:
            self.assertIn(str((w / "review.json").resolve()), text)
        self.assertEqual(text.count("### Light review"), 1)
        self.assertIn("Produce BackupFailureAudit evidence.", text)

    def test_batch_prompt_refuses_a_folder_without_a_passing_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            prompt, errors = ticket_core.batch_review_prompt(TEMPLATE, [Path(tmp)])
        self.assertEqual(len(errors), 1)
        self.assertIn("no draft.json", errors[0])

    def test_a_missing_blocks_link_is_a_blocker_and_other_dependencies_stay_gaps(self):
        severities = ticket_core.rubric_severities()
        self.assertEqual(severities["missing-blocks-link"], "blocker")
        self.assertEqual(severities["dependencies"], "gap")

    def test_batch_prompt_asks_for_a_cross_draft_ordering_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            works = []
            for name in ("a", "b", "c"):
                w = Path(tmp, name)
                w.mkdir()
                Path(w, "draft.json").write_text(json.dumps(self.single()), encoding="utf-8")
                works.append(w)
            prompt, errors = ticket_core.batch_review_prompt(TEMPLATE, works)
        self.assertEqual(errors, [])
        self.assertIn("`missing-blocks-link` runs across the whole batch", prompt)
        self.assertIn("compare", prompt)
        self.assertIn("every draft's `links`", prompt)
        self.assertIn("the draft that is blocked", prompt)

    def test_filter_puts_a_missing_blocks_link_first_on_the_blocked_draft(self):
        # Draft B's text says it waits for draft A and B has no link: the reviewer
        # writes this finding in B's file, even if it called it a gap.
        missing = {"check": "missing-blocks-link", "severity": "gap", "where": "Context, bullet 1",
                   "finding": "says it waits for the first draft, no blocks link",
                   "question": "Link this draft as blocked by the first one, or say why not?"}
        noise = [{"check": c, "severity": "gap", "where": "w", "finding": "f", "question": "q"}
                 for c in ("why", "scope", "size", "dependencies", "action", "title")]
        out = ticket_core.review_filter(TEMPLATE, json.dumps(noise + [missing]))
        self.assertEqual(out["blockers"], 1)
        self.assertEqual(out["questions"][0]["check"], "missing-blocks-link")
        self.assertEqual(out["questions"][0]["severity"], "blocker")
        self.assertEqual(out["questions"][0]["reviewer_severity"], "gap")
        # With the link in place the reviewer has nothing to report on B.
        self.assertEqual(ticket_core.review_filter(TEMPLATE, "[]")["blockers"], 0)

    def test_filter_cli_reads_light_review_from_the_draft_beside_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "draft.json").write_text(json.dumps(self.child()), encoding="utf-8")
            Path(tmp, "review.json").write_text(self.gap_items(), encoding="utf-8")
            tpath = Path(tmp, "template.json")
            tpath.write_text(json.dumps(TEMPLATE), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                ticket_core.main(["review-filter", "--template", str(tpath), str(Path(tmp, "review.json"))])
            filtered = json.loads(Path(tmp, "review-filtered.json").read_text(encoding="utf-8"))
        self.assertTrue(filtered["light_review"])
        self.assertEqual(len(filtered["questions"]), 6)


if __name__ == "__main__":
    unittest.main()
