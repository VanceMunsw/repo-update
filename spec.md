# Document Update Agent Spec

## 1. Goal

Build a terminal-based documentation update agent for local repositories.

The agent should let the user chat naturally, understand requests such as
"check/update the docs for this repo", scan the target repository, compare
source facts with existing documentation, and produce reviewable documentation
update proposals.

The 6-day minimum successful deliverable is a **Docs Diff Agent**:

- Input: a local repository path.
- By default, compare the current code changes against a git base ref and
  identify documentation updates needed for those changes.
- Scan source code and existing docs as structured local data, but never send a
  full repository scan directly to the LLM.
- Detect stale, missing, or orphaned documentation within the selected scope.
- Produce patch proposals with evidence and suggested diffs.
- Do not write changes to disk by default.

## 2. Priority

1. **Docs Diff Agent**
   - Must succeed.
   - Primary workflow: "I changed code; help me update the docs for this
     change."
   - Uses git diff scope by default to keep the candidate source facts and docs
     small enough for reliable LLM review.
   - Can run a bounded full-scan audit explicitly, but full-scan is not the
     default v1 workflow.
   - Finds mismatches between changed source facts and existing documentation.
   - Produces structured proposals.

2. **Interactive Docs Editor**
   - Built on top of the diff agent.
   - Lets the user inspect proposals and revise them through natural language.
   - Writing changes to disk is a stretch goal.

3. **Repo Summary Agent**
   - Smaller side capability.
   - Useful for projects with little or no documentation.
   - Generates a simple project summary.

4. **Documentation System Generator**
   - Lowest priority.
   - If no docs system exists, asks whether the user wants one generated.

## 3. Product Shape

The final product should feel like a terminal chat agent:

```text
> help me check D:\project\connectonion docs
Agent:
  I will scan source code, README, and docs/, then exclude prompt/template markdown.
  ...
  Found 5 documentation update proposals.
```

During development, temporary debug scripts are allowed, for example:

```text
scripts/debug_scan_repo.py
scripts/debug_align_docs.py
```

These scripts are for testing pipeline slices only and are not the final product
interface.

## 4. Core Scope

### In Scope for v1

- Python repositories as the main supported target.
- Lightweight JavaScript/TypeScript scanning as a secondary capability.
- README and docs markdown synchronization.
- User-facing usage changes:
  - CLI commands.
  - CLI options.
  - installation and run instructions.
  - configuration and environment variables.
- Developer-facing API changes:
  - public classes.
  - public functions.
  - public modules.
  - changed signatures.
  - documented API names that no longer match source.
- Terminal report of proposals.
- Proposal detail inspection.
- Natural-language proposal revision, if time allows.

### Default v1 Workflow

The main v1 product should optimize for this user story:

```text
I changed code locally or on a branch. Help me update the relevant docs before I
merge or commit.
```

The default check should therefore be **diff-scan**:

- If the target repository is a git repository, compare the current branch or
  working tree against a base ref.
- Support an explicit `--base` option.
- If `--base` is omitted, try `origin/main` first, then `main`.
- Use the diff to identify changed source files and changed source facts.
- Use documentation selection and claim signals to find likely affected docs.
- Generate proposals only from the narrowed candidate set.

Full repository audit remains available as an explicit mode, but it is not the
default because large repositories can produce too many source facts and
documentation candidates for a useful LLM prompt.

### Out of Scope for v1

- Full automatic documentation system generation.
- Deep multi-language semantic understanding.
- Running the target project dynamically to infer behavior.
- Large cross-file documentation rewrites.
- Automatic write-to-disk by default.
- Persistent interactive sessions by default.
- Multi-model routing or cost-aware model selection.

## 5. Scan Scope and Change Sources

The agent supports multiple evidence scopes. These modes are related but not
equivalent, and the UI/report must make the active scope clear.

### `diff-scan`

Default v1 mode.

Purpose:

- Find documentation updates needed for the user's current code changes.

Assumption:

- The base ref's code and docs are good enough to use as the comparison point.
- If old docs were already stale before the current code change, diff-scan may
  not catch that historical issue.

Inputs:

- target repo path.
- optional `--base`.
- current working tree, staged changes, or current branch compared with base.

Base ref behavior:

- If `--base` is provided, use it.
- Otherwise try `origin/main`.
- If `origin/main` is unavailable, try `main`.
- If no usable base ref exists, ask the user to provide `--base` or fall back to
  a bounded `full-scan` summary.

Output should be based on:

- changed source files.
- changed public API facts.
- changed CLI facts.
- changed environment/config facts.
- relevant docs selected from README and `docs/**/*.md`.

### `full-scan`

Explicit audit mode.

Purpose:

- Inspect the current repository state for possible stale, missing, or orphaned
  documentation, including older issues unrelated to the current branch.

Limitation:

- v1 full-scan does not use git commit history to prove when docs became stale.
- v1 full-scan must be aggressively bounded, ranked, chunked, and paginated.
- v1 full-scan should be treated as a best-effort audit, not a guarantee that
  all documentation issues are found.

### Future `history-scan`

Deferred beyond the default v1 flow unless time permits.

Purpose:

- Use docs' last-touch commits as anchors, then inspect source commits after
  those anchors to find likely missed documentation updates.

Limitation:

- A document's last commit time does not prove the document was correct at that
  time.
- This mode is useful for recent-change discovery, not full correctness.

## 6. Scale and Token Budget Rules

The agent must separate local scan volume from LLM prompt volume.

Hard rule:

```text
The agent never sends full repository scan output to the LLM.
```

Required behavior:

- Full source scans may produce large structured local indexes.
- Reports and prompts must use summaries, limits, ranking, and pagination.
- File tree output is debug/report material, not default LLM context.
- Source facts must be filterable by kind, confidence, module, and evidence.
- Documentation must be chunked by section before alignment.
- LLM calls should receive only the relevant source facts, relevant doc chunks,
  and compact evidence snippets.

Recommended limits:

- maximum file tree entries displayed in reports.
- maximum source facts displayed in reports.
- maximum source facts sent to an LLM call.
- maximum documentation chunks sent to an LLM call.
- omitted counts whenever output is truncated.

## 7. Target Acceptance Repository

Primary manual acceptance repository:

```text
D:\project\connectonion
```

Expected manual testing approach:

- Prefer the default diff-scan workflow:
  - start from a base ref where code and docs are believed to be aligned.
  - make or keep a local/branch code change.
  - leave relevant docs unchanged.
  - verify the agent detects the needed documentation update.
- Use explicit full-scan only for broader audit experiments.

The acceptance focus should be:

- New or changed CLI options are missing from docs.
- Public API signatures changed but docs still show old usage.
- README or docs describe commands/API that no longer exist.
- Prompt-like markdown files are not proposed for modification.

## 8. Documentation Selection

The v1 documentation selection scope is:

- root `README.md`
- `docs/**/*.md`

The agent must avoid treating every markdown file as editable docs because some
markdown files may be LLM prompts, templates, examples, or fixtures.

### Default Includes

- `README.md`
- `docs/**/*.md`

### Default Excludes

- `prompts/**`
- `**/prompts/**`
- `**/prompt*/**`
- `**/*prompt*.md`
- `**/fixtures/**`
- `**/testdata/**`
- `**/examples/**`
- `CHANGELOG.md`
- `LICENSE.md`
- `CONTRIBUTING.md`

### Content Heuristics

Even if a file matches the include rules, it should be excluded or flagged if it
looks like an LLM prompt or template.

Signals include:

- Phrases such as `system prompt`, `developer message`, or `You are an AI`.
- Heavy use of placeholders like `{name}`, `{{variable}}`, `<context>`,
  `<instructions>`.
- Few-shot examples or role-labeled messages.
- Content that appears written for a model rather than for a human developer.

### Configuration Override

The design should support a future project config such as:

```yaml
docs_agent:
  include:
    - README.md
    - docs/**/*.md
  exclude:
    - prompts/**/*.md
    - "**/*prompt*.md"
  force_include:
    - docs/prompt-engineering-guide.md
  force_exclude:
    - docs/internal-template.md
```

For v1, the core behavior can be default rules plus heuristics. Config support
may be added once the base selector is stable.

## 9. Source Understanding

The agent should build a source inventory rather than simply summarize a file
tree.

### Python Main Path

The scanner should extract:

- project metadata from `pyproject.toml`, `requirements.txt`, `setup.py`.
- modules and packages.
- classes.
- functions.
- methods.
- signatures.
- docstrings.
- imports.
- entry points.
- `if __name__ == "__main__"` blocks.
- common CLI framework usage:
  - `argparse`
  - `click`
  - `typer`
- common web route patterns, as stretch:
  - FastAPI
  - Flask
- environment variables and config keys, as feasible.

### JavaScript/TypeScript Lightweight Path

The scanner may extract:

- `package.json`.
- npm scripts.
- exported functions/classes by lightweight parsing or regex.

JS/TS support is not a primary acceptance criterion.

### Other Languages

Other languages degrade to:

- file tree.
- obvious config files.
- names and high-level structure.

## 10. Public API Detection

Public/developer-facing Python API detection uses a mixed strategy.

Priority:

1. Objects listed in `__all__`.
2. Objects re-exported from package `__init__.py`.
3. API names already mentioned in docs.
4. Non-underscore top-level classes/functions/modules.
5. Low-confidence candidates should be reported cautiously and should not
   automatically receive aggressive patch proposals.

Example:

```text
High confidence:
- connectonion.Agent is re-exported from connectonion/__init__.py and documented.

Medium confidence:
- connectonion.tracing.start_trace looks public but is not exported.

Low confidence:
- connectonion.utils.normalize_name looks public but may be internal.
```

## 11. Documentation Claim Signals

v1 should not ask the LLM to freely read the whole repository and infer
everything. Instead, rules should extract structured signals from markdown and
then the LLM should judge local semantic relationships.

Rule-based extraction:

- markdown headings.
- section line ranges.
- fenced code blocks.
- inline code spans.
- CLI-looking commands.
- API-looking names.
- environment variable names.
- config keys.
- links to files/modules.

LLM responsibilities:

- decide whether a doc section describes a source fact.
- decide whether a doc claim is stale.
- decide whether a source fact is missing from docs.
- choose the best target file and section.
- generate the proposal explanation and patch.

## 12. Alignment Issue Types

The aligner should produce three issue types:

### `stale_claim`

The documentation says something that conflicts with current source.

Example:

```text
README says connect(url) is the public API.
Source now defines connect(url, timeout=30).
```

### `missing_doc`

The source contains a user-facing or developer-facing capability that docs do
not cover.

Example:

```text
CLI supports --profile, but docs/usage.md does not mention it.
```

### `orphan_doc`

The documentation describes a command, option, API, or behavior that cannot be
found in current source.

Example:

```text
docs/cli.md describes connectonion init --legacy, but no such option exists.
```

## 13. New Feature Documentation Strategy

New source capabilities should not automatically create docs noise. The agent
should focus on capabilities that are likely user-facing or developer-facing.

v1 should prioritize:

- CLI command changes.
- CLI option changes.
- installation/run/config changes.
- environment variable changes.
- public API changes.
- already-documented APIs whose source changed.

v1 should treat these as lower-priority hints:

- internal helper additions.
- internal module reorganizations.
- architecture changes without obvious user/developer impact.

## 14. Proposal Data Model

The internal output should be proposal-based even if the v1 terminal UI shows a
simple report.

Suggested model:

```python
class Evidence:
    file: str
    line_start: int | None
    line_end: int | None
    snippet: str
    reason: str


class PatchProposal:
    id: str
    type: Literal["stale_claim", "missing_doc", "orphan_doc"]
    target_file: str
    target_section: str | None
    summary: str
    reason: str
    source_evidence: list[Evidence]
    doc_evidence: list[Evidence]
    confidence: float
    suggested_change: str
    suggested_diff: str | None
    status: Literal["pending", "accepted", "rejected", "needs_review"]
    requires_user_confirmation: bool
```

## 15. Patch Strategy

Each proposal should include:

- natural-language summary.
- source evidence.
- doc evidence.
- suggested target file and section.
- suggested markdown change.
- unified diff when possible.

Patch rules:

- Do not write to disk by default.
- Validate generated diffs with a dry-run.
- If diff validation fails, keep the proposal but mark it `needs_review`.
- Prefer small markdown insertions/replacements.
- Avoid large full-file rewrites.
- New document files may be proposed, but they must set
  `requires_user_confirmation=True`.

## 16. LLM Strategy

Use a hybrid approach:

- Local rules and AST parsing produce facts and candidates.
- The LLM performs local semantic judgment and patch generation.

The code should use LangChain chat model interfaces, with configuration loaded
from `.env`.

v1 limitation:

- A single configured chat model is assumed.
- No automatic model routing.
- No fallback models.
- No cost-aware scheduling.

## 17. LangGraph Role

LangGraph should orchestrate workflow state, not hide business logic inside
nodes.

Candidate workflow:

```text
ParseUserIntent
  -> SelectRepo
  -> DetermineScanScope
  -> ResolveGitBaseRef
  -> CollectChangedFiles
  -> ScanRepo
  -> ExtractSourceFacts
  -> NarrowFactsToScope
  -> SelectDocs
  -> ExtractDocSignals
  -> RetrieveRelevantDocChunks
  -> AlignFactsAndClaims
  -> GenerateProposals
  -> ValidatePatches
  -> PresentReport
```

Business logic should live in domain modules:

- `scanning/`
- `git/`
- `docs/`
- `alignment/`
- `patches/`
- `ui/`

## 18. Terminal UI

v1 terminal UI should support:

- natural chat.
- intent detection for documentation checking requests.
- repo path selection from user text.
- running the docs alignment pipeline.
- showing proposal list.
- showing proposal details.
- natural-language proposal revision, if feasible.

Stretch:

- accept/reject proposals.
- apply accepted proposals to disk after explicit confirmation.

## 19. State Management

v1 state management:

- Keep terminal session state in memory.
- Optionally dump debug session data to `.runs/<timestamp>/session.json` in the
  agent project.
- Do not write `.doc-agent/` into the target repository.
- No cross-process session restore.
- No long-term memory.

Limitation:

> v1 does not persist interactive sessions by default. If the terminal process
> exits, proposal state and chat state are lost unless debug dump is enabled.

## 20. Test Strategy

The main acceptance signal is whether the agent is useful on
`D:\project\connectonion`.

However, the project should also include minimal fixture repositories to keep
development stable.

### Fixture Repositories

Create fake repos under:

```text
tests/fixtures/repos/
```

Initial fixtures:

```text
tests/fixtures/repos/python_cli_stale_docs/
  README.md
  docs/usage.md
  pyproject.toml
  stalecli/
    __init__.py
    cli.py

tests/fixtures/repos/python_api_stale_docs/
  README.md
  docs/api.md
  pyproject.toml
  staleapi/
    __init__.py
    client.py

tests/fixtures/repos/python_prompt_exclusion/
  README.md
  docs/usage.md
  docs/agent_prompt.md
  prompts/system.md
  promptapp/
    __init__.py
    cli.py
```

### What Fixtures Validate

`python_cli_stale_docs`:

- Source has a CLI option such as `--profile`.
- Docs omit or misdescribe it.
- Expected proposal type: `missing_doc` or `stale_claim`.

`python_api_stale_docs`:

- Source public function signature changed.
- Docs still show old signature.
- Expected proposal type: `stale_claim`.

`python_prompt_exclusion`:

- Prompt-like markdown exists under docs and prompts.
- Expected behavior: selector excludes prompt files and does not propose edits.

### Git Fixture Tests

Diff-scan and future history-scan need tiny git repositories in tests. These
fixtures should be created by test helper code, not stored as committed `.git`
directories.

Recommended helper behavior:

1. Copy a plain fixture directory into a temporary test directory.
2. Run `git init`.
3. Configure local test identity:

   ```text
   git config user.email test@example.com
   git config user.name "Docs Agent Test"
   ```

4. Commit the base state where code and docs are aligned.
5. Modify source code only.
6. Commit the source-only change or leave it in the working tree, depending on
   the behavior being tested.
7. Run diff-scan against the temporary repository.

Initial git fixture scenarios:

`git_diff_cli_option`:

- Base commit: CLI exposes `--name`, docs mention `--name`.
- Change: CLI adds `--profile`, docs unchanged.
- Expected structured result: changed CLI fact includes `--profile`; candidate
  docs include `README.md` or `docs/usage.md`.

`git_diff_api_signature`:

- Base commit: public API is `connect(url)`, docs mention `connect(url)`.
- Change: source becomes `connect(url, timeout=30)`, docs unchanged.
- Expected structured result: changed public API fact includes the new
  signature; candidate docs include the API docs.

Do not test LLM wording in git fixture tests. Test only deterministic git diff
parsing, changed-file narrowing, fact extraction, and candidate doc selection.

### Test Philosophy

Do not assert exact LLM wording. Instead assert structural behavior:

- scan scope.
- changed source files.
- changed source facts.
- candidate docs.
- proposal type.
- target file.
- source evidence file.
- non-empty reason.
- diff validation status, when applicable.

Testing layers:

- Pure unit tests: selectors, scanners, fact extractors, markdown parsers, and
  ranking functions.
- Tiny git fixture tests: diff/base handling and changed-fact narrowing.
- Manual acceptance: `D:\project\connectonion` should produce bounded,
  reviewable output without exceeding configured limits.

## 21. Suggested Module Structure

```text
doc_agent/
  main.py

  core/
    config.py
    models.py
    paths.py

  scanning/
    repo_scanner.py
    python_scanner.py
    js_scanner.py
    file_tree.py
    facts.py

  git/
    diff.py
    refs.py
    changes.py

  docs/
    selector.py
    markdown_parser.py
    claim_signals.py

  alignment/
    retriever.py
    aligner.py
    prompts.py

  patches/
    generator.py
    validator.py

  graph/
    state.py
    workflow.py
    nodes.py

  ui/
    terminal.py
    commands.py
    renderer.py

tests/
  fixtures/
    repos/
      python_cli_stale_docs/
      python_api_stale_docs/
      python_prompt_exclusion/
```

Principles:

- `scanning/` extracts source facts.
- `git/` finds the active change scope and changed source files/facts.
- `docs/` selects and parses documentation.
- `alignment/` compares facts and docs.
- `patches/` generates and validates diffs.
- `graph/` orchestrates.
- `ui/` handles terminal interaction and rendering.

## 22. Seven-Day Plan

Day 1 is already complete. The remaining work is planned as six additional
days, so the project now uses a seven-day plan with Day 2 through Day 7 focused
on the diff-first product path.

### Day 1: Repo Scan and Docs Selection

Goals:

- Input repo path.
- Scan file tree.
- Select README/docs markdown.
- Exclude prompt/template markdown.
- Extract basic Python modules/classes/functions.
- Create initial fake repos.

Acceptance:

- Prompt markdown is excluded in fixture repo.
- `D:\project\connectonion` produces a docs candidate report.
- This stage can run without LLM.

Status:

- Complete.

### Day 2: Repo Facts Extraction and Scale Controls

Goals:

- Extract public API candidates.
- Detect `__all__`.
- Detect `__init__.py` re-exports.
- Detect CLI commands/options.
- Detect env vars/config keys where feasible.
- Output structured repo facts with source evidence.
- Assign confidence/priority to facts.
- Add bounded debug/report output with omitted counts.
- Make facts filterable by kind, module, confidence, and file path.

Acceptance:

- CLI fixture identifies the new option.
- API fixture identifies public function and signature.
- `connectonion` outputs major public API and CLI facts.
- Large reports are truncated predictably and show omitted counts.

### Day 3: CLI/Public API Fact Quality

Goals:

- Improve public API confidence rules from Day 2.
- Improve `argparse` extraction enough to identify commands, options, defaults,
  help text, and parser construction patterns in realistic repos.
- Add best-effort `click` and `typer` recognition if time permits.
- Extract pyproject entry points and console scripts.
- Extract environment variable usage from common patterns.
- Add focused debug output for facts by kind/module/file.

Acceptance:

- CLI fixture identifies option flags, defaults, and source evidence.
- API fixture identifies public function signatures and public confidence.
- `connectonion` outputs major public APIs and CLI facts without flooding the
  terminal.
- Fact output can be narrowed by kind and file/module.

### Day 4: Doc Structure, Claim Signals, and Candidate Ranking

Goals:

- Parse markdown sections.
- Extract code blocks, inline code, CLI snippets, API names, env vars.
- Chunk docs by section.
- Rank candidate docs/chunks for a source fact.
- Enforce doc chunk and prompt-size limits before any LLM call.
- Add bounded debug output for doc chunks and claim signals.

Acceptance:

- Fixtures locate stale API/CLI mentions.
- `connectonion` docs can be grouped by relevant sections.
- Prompt-like markdown remains excluded from candidates.
- Candidate doc output is bounded when many docs exist.

### Day 5: Git Diff Scope, Changed Facts, and Git Fixture Tests

Goals:

- Add git helpers for ref detection and diff parsing.
- Support explicit `--base`.
- Default base resolution: `origin/main`, then `main`.
- Identify changed source files from git diff.
- Extract changed public API, CLI, env, and config facts.
- Add tiny git fixture tests for diff-scan behavior.
- Keep GitHub/remote-repository testing as manual acceptance or post-v1, not a
  required automated test dependency.

Acceptance:

- Diff fixture with a new CLI option identifies the changed option.
- Diff fixture with a changed API signature identifies the changed signature.
- If no base ref is available, the agent reports a clear fallback/next step.
- Diff-scan produces a smaller candidate set than full-scan.

### Day 6: Alignment Pipeline and Proposal Generation

Goals:

- Connect LangChain ChatModel.
- Add initial LangGraph pipeline.
- Retrieve only relevant changed facts and doc chunks.
- Generate `PatchProposal` objects.
- Produce natural-language suggestions and unified diffs where possible.
- Ensure proposal generation works in diff-scan first, with full-scan as an
  explicit bounded mode.

Acceptance:

- CLI fixture produces `missing_doc` or `stale_claim`.
- API fixture produces `stale_claim`.
- Proposals include evidence, confidence, target file, and active scan scope.
- LLM prompts never include full repo scan output.

### Day 7: Patch Validation, Terminal Report, and Manual Acceptance

Goals:

- Add diff dry-run validation.
- Mark proposal status.
- Render terminal report.
- Allow proposal detail inspection.
- Add initial proposal revision, if feasible.
- Test against `D:\project\connectonion`.
- Optionally run manual GitHub/remote acceptance if a suitable repo and
  credentials are available, but do not make this a required automated test.
- Tune prompts, scanners, and reports.
- Document limitations.
- Stretch: apply accepted proposals after explicit confirmation.

Acceptance:

- Agent finds at least one real or intentionally-created stale/missing doc issue
  in `connectonion`.
- Output includes useful evidence.
- Default flow is diff-scan with `--base` support.
- Prompt markdown is not modified.
- No automatic writes unless explicitly confirmed.

## 23. Known Limitations

- v1 is Python-first.
- JS/TS support is shallow.
- Other languages are best-effort only.
- No dynamic execution of target repos.
- No default persistent session storage.
- No multi-model routing.
- No default write-to-disk.
- No guarantee that every source change deserves documentation.
- Diff-scan assumes the selected base ref is a reasonable comparison point; it
  may miss documentation issues that existed before the current change.
- Full-scan is bounded and best-effort in v1; it does not use commit history to
  prove when a document became stale.
- History-scan based on docs' last-touch commits is deferred unless time
  permits.
- LLM-generated diffs may fail validation and fall back to natural-language
  suggestions.

## 24. Open Questions

- Should the final command be `python -m doc_agent.main`, `doc-agent`, or both?
- Should config override support be implemented in v1 or left as a near-term
  extension?
- What are the highest-value docs inside `D:\project\connectonion` for manual
  acceptance?
- Should write-to-disk be included in the 6-day target or explicitly deferred?
