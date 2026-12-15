---
name: file-pr
description: Use Review table format A for every pull request title and body you create, draft, rewrite or update. Validate the final Markdown before submission. For review comments alone, use leaving-pr-comments.
---

# Write a pull request for a reviewer

Check the existing PR, repository requirements, actual base and branch diff.
Preserve existing issue links, required disclosures and other authors' content.
Match recent title conventions. Name the outcome in plain English, for example
“Resume interrupted uploads with Retry”. Never add agent attribution.

## Review table · format A

Start with [the template](assets/body.md). See [worked examples](references/examples.md).
Keep this order for every size of change. Aim for 100 visible words, at most
150 in the standard body. Use the same language as the product. Give each
fact one home. Leave implementation inventories and commit summaries out.

1. **What / Why / How**. Open with the two-column table, one short sentence
   per row. Describe the new behavior, the problem it solves and the mechanism
   a reviewer needs to understand. For internal work, explain the maintainer
   impact. Use bold for key controls and backticks for exact values.
2. **Demo**. Explain the example in one line. For UI work, use visual-qa and
   capture the real application with disposable data. Prefer matching before
   and after images in a table. Use a short clip for interactions. Cover
   relevant phone and desktop layouts, review the captures and verify that
   reviewers can open the uploaded URLs. Use direct image URLs for embeds
   and stable page links for clips. Simulations and fixtures cannot replace
   real UI proof. If blocked, disclose the gap and leave delivery incomplete.
   For other work use a short input/output example, measured comparison,
   documentation excerpt or concrete maintenance check. Never invent results.
3. **Verification**. Use task list items with a short bold check name and
   its observed outcome. Include the changed path and a nearby case when
   relevant. Mark only passing checks complete. Leave failed, skipped or
   blocked checks unchecked with the reason. State what remains uncertain.
4. **Optional**. Fold useful reproduction steps under “How to verify this
   yourself”. Put material limitations outside the fold in a GitHub NOTE
   or WARNING. Remove empty sections, filler and unused placeholders.

## Before submitting

Save the exact outgoing Markdown to a temporary file. From this skill folder run
`python3 scripts/check_body.py BODY.md` and add `--ui` for interface changes.
Fix errors and rerun after edits. Read the result on a narrow screen. The
checker verifies structure only. Independently confirm evidence, readability,
test claims, privacy and working links. If repository rules mandate another
layout, preserve those requirements and validate the standard portion separately
where possible. Report any exception. Do not silently drop mandatory fields.

Only publish or edit a PR when authorized. Reuse an existing PR. Open ready
for review unless a draft was requested or required. Prefer host PR tools.
If GitHub CLI creation hits a GraphQL rate limit, check for an existing PR
before retrying through REST. Confirm the posted body and attachments, then
use pr-follow-through for CI and feedback. Use leaving-pr-comments for any
necessary follow-up comment.
