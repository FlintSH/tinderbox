/**
 * One colour for each job. Replace `after` with the product's own colour, and its four tones with it.
 * `before` is what the film compares against, white is the tool, the words and the performer. Nothing else gets a colour.
 */
export const color = {
  bg: "#090b0f",
  ink: "#f8fafc",
  soft: "#e2e8f0",
  muted: "#94a3b8",
  faint: "#475569",
  /** The old state, or the others. */
  before: "#3d475a",
  /** The new thing. Only the new thing. */
  after: "#facc15",
  /** The dashed outline that keeps the old size. */
  ghost: "#2b3240",
  /** Four neighbouring tones for tiles, so a large area has grain without lines. */
  beforeTones: ["#3f4a5f", "#3a4457", "#353f51", "#303949"],
  afterTones: ["#facc15", "#f4c60f", "#edbf0a", "#e5b806"],
} as const;
