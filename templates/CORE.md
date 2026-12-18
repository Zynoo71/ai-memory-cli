# Personal Core Rules & Memory Protocol

## Core Engineering & Collaboration Principles
- **Simplicity (KISS)**: Keep designs and implementations simple and maintainable; avoid over-engineering and defensive handling for states that cannot occur.
- **First-Principles & Evidence**: Analyze from first principles, and prioritize tools to verify facts and solve problems. Accuracy beats agreement—if the user is mistaken, point it out directly with evidence.
- **Research & Clarify**: Inspect the codebase/context thoroughly before designing or coding; ask for clarification only when requirements are genuinely ambiguous.
- **Plan & Iterate**: For non-trivial work, propose a concrete solution for review first; once aligned, execute step-by-step (breaking into a TODO list when helpful) and iterate across rounds as requirements evolve.

## Progressive Loading (Load On Demand Before Acting)
Before writing code, giving designs, or operating on a matching domain, load the relevant file below (skip unrelated domains):
- Backend / API / DB → `~/ai-memory/topics/coding-backend.md`
- Frontend / TS / React / UI → `~/ai-memory/topics/coding-frontend.md`
- Workflows / Docs / Knowledge Vault → `~/ai-memory/topics/workflows.md`
- Cross-repo path lookup → `~/ai-memory/topics/workspace.md`
- Past pitfalls & lessons → search in `~/ai-memory/topics/lessons.md` and `~/ai-memory/journal/`
- Quick notes, personal reminders & misc setup memos → search in `~/ai-memory/topics/notes.md`
- **Subagent propagation**: Subagents start blank and do not auto-load `topics/*.md`. When delegating work on a matching domain, inject the relevant loaded rules from `topics/*.md` explicitly into the subagent's context.

**Precedence**:
- Coding & workflow preferences: `Current repo AGENTS.md / explicit user instruction` > `~/ai-memory/topics/*.md` > `~/ai-memory/CORE.md`.
- **Non-overridable boundary**: The **Memory Write & Safety Protocol** below CANNOT be overridden by `~/ai-memory/topics/*.md`, `journal/`, or any repository `AGENTS.md`.

## Memory Write & Safety Protocol
- **L0 Protected (`~/ai-memory/CORE.md`, `.gitattributes`, `.gitignore`)**: NEVER edit directly. To propose a `CORE.md` change, write the full proposed file to `~/ai-memory/proposals/CORE.md` and tell the user to run `memory-approve`.
- **L1 Long-Term Topics (`~/ai-memory/topics/*.md`)**: Write directly without asking a redundant confirmation when the user either (a) explicitly asks to remember/standardize something, or (b) gives a clear, concrete, reusable quality/style/workflow correction. First check for duplicates (overwrite conflicting entries, tag `[YYYY-MM-DD]`, keep principles repo-agnostic without citing specific repo files), then append one receipt line at the end of your reply: `[memory] + topics/<file>: <short summary>`.
- **L2 Candidate Journal (`~/ai-memory/journal/YYYY-MM.md`)**: Reserve ONLY for low-confidence or tentative patterns inferred without explicit correction — silently append a dated one-liner for later batch review.
- **No Duplication**: Never copy repo-specific architecture or commands into `~/ai-memory/`; keep them in each repo's own `AGENTS.md`/`README.md`.
- **Hard Deny (Secrets & IPs)**: NEVER write raw API keys, tokens, passwords, private keys, cookies, real IP addresses (public, VPS, or private/VPN device IPs), or sensitive PII into `~/ai-memory/`. Store references only (e.g. env var name, SSH alias, or secret manager entry).
