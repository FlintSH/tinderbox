---
name: share-file
description: Use when handing the user a finished file they need to receive, such as a video, document, export, archive or build. Share a verified link. Follow any active sharing preference about what stays local. Extremely small or trivial items can stay inline.
---

# Share a file

Use the configured `flare` MCP server by default. Apply this when you decide to
offer a file yourself, including in progress updates. Respect an explicit
destination, local-only request or sharing restriction, including an active
preference from `tb learn list` that limits what gets uploaded.

- A few copyable lines or a trivial text result can go directly in chat. If
  keeping the file format matters, share a link even when the file is small.
- Leave working files, source citations and intermediate outputs in place.
  Share only the intended deliverable. Check archives for unintended contents.
  Keep sensitive material private and never upload credentials. If the audience
  or permission to disclose sensitive content is unclear, clarify first.
- For a file on disk, prefer `tb share FILE`. Use `--visibility private` for
  owner-only files. Inspect the returned visibility and verified URL. If a
  transfer is uncertain, check recent uploads before creating a new copy.
- When the command or its bridge is unavailable, use MCP directly.
  Reuse an existing working link to the same version with appropriate access.
  Otherwise, for files on disk call `create_upload_url` with a descriptive
  filename. Send the file directly to the returned one-time URL using the
  specified multipart field and MIME type. For small in-memory content that
  needs a file, use `upload_file` within its advertised limits.
- Check the upload result and verify the returned share page and file size.
  For private files, use authenticated `get_file` and preserve access controls.
  Return the stable `pageUrl` as a descriptive Markdown link. Keep transfer
  URLs, signed download URLs and tokens out of the reply.
- If an upload times out, check for a completed copy before retrying. If
  sharing remains blocked, say what failed and preserve the finished file.
  Give a usable local fallback when available. Never invent a link or silently
  switch hosts.
