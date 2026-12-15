---
name: commit-style
description: Use whenever drafting or writing a git commit message, including amendments and squash merges. Write one short, plain, all-lowercase line.
---

# Commit style

Read the diff going into the commit. Say what changed in a few words, starting with a verb. For several related edits, name the shared outcome once.

Use lowercase throughout, including acronyms. Skip prefixes, scopes, emoji, trailing punctuation, and the body. Leave implementation details, test results, and checklists in the PR.

- `polish ux for new features`
- `keep link shortening in links`
- `fix upload retries`
- `simplify mcp setup`

Honor explicit user instructions and required repository formats. Preserve machine-required syntax such as `fixup!` and its target subject. This skill sets wording only. It never authorizes a commit, push, or merge.
