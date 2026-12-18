---
description: Build a shareable report of how the plugin is used, from this machine's own Claude Code session logs. Typed command only.
disable-model-invocation: true
argument-hint: [--since YYYY-MM-DD]
---

# /plan-usage-report — usage report from local session logs

Turn this machine's Claude Code session logs into one Markdown report of where
the plugin's time and tokens go: tokens per session kind and plugin version,
questions and where they came from, permission and hook denials, bookkeeping,
the first turn's context by source, and the environment by name. The report
holds counts and names only, so it can be shared once the user has read it.

**The script does all the reading and counting; you never read a log.** That
is what makes two reports comparable across machines, users and versions. Do
not open, search or summarize any `.jsonl` file or anything under
`.claude/projects/`, and do not compute a figure the script did not print.

The script reads the session logs and Claude Code's configuration (settings,
the installed plugins list, the user `CLAUDE.md` and memory file sizes) and
nothing else. It sends nothing over the network and changes no setting.

1. **Pick the output folder**: the session's scratchpad folder when the
   harness gives one, otherwise a new temporary folder. Never the repository
   working tree.
2. **Run the script**, passing `--since <day>` only when `$ARGUMENTS` carries
   it (`python` instead of `python3` where that is the interpreter's name):

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/staged-rollout/scripts/usage_report.py" --out-dir <folder>
   ```

   - **Exit 0:** it printed one JSON line naming `usage-report.md` and
     `usage-report.json` with the headline figures.
   - **Exit 2:** show its one-line message (no logs found, a bad `--since`,
     a folder it could not write) and stop.
   - **Exit 3:** the privacy guard found a path or a project name in the
     report and wrote nothing. Say so in one line and stop; do not work
     around it or write a report by hand.
3. **Summarize in at most five lines**, from the printed JSON and, if needed,
   `usage-report.json`: the sessions and date span, where the tokens went by
   session kind, the cache-read share, questions and hook denials, and how
   stage sessions were started (by hand or by a runner). Quote no figure the
   files do not hold.
4. **Show the report**: hand `usage-report.md` over with the file-sending
   tool when the app offers one, otherwise give its full path. Mention that
   `usage-report.json` beside it carries the same figures, stamped with the
   report version, for merging reports from several machines.
5. **Ask the user to read the report before sharing it.** It holds no code,
   prompts, paths or project names (projects are P1, P2…), but they decide
   what leaves their machine. This command never sends it anywhere.

The report's own "Known limits" and "Measured fields" sections say what it
could not measure: logs older than the retention setting (`cleanupPeriodDays`,
30 days by default) are gone; question categories and go-ahead replies are
keyword matches; operator messages in logs without the `origin` field are
told apart by shape, which is unreliable in the VS Code extension.
