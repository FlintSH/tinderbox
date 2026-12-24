import raw from "./data/numbers.json";

/**
 * Every number on screen comes from data/numbers.json, with what was measured and where it came from.
 * Never type a measured value into a scene: a corrected measurement then changes the film everywhere at once.
 *
 * An entry has `before` and `after` for something that changed, or one `value` for something that is so. `of` makes it "31 of 31".
 */
type About = { unit: string; what: string; source: string; digits?: number };
type Change = About & { before: number; after: number; better: string };
type Count = About & { value: number; of?: number };
export type Key = keyof typeof raw;

/** Seconds get two decimals, everything else is a whole number unless the entry says `digits`. */
export const text = (v: number, unit = "", digits = unit === "s" ? 2 : 0) => v.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });

const change = (m: Change) => {
  const ratio = m.better === "higher" ? m.after / m.before : m.before / m.after;
  const cut = Math.round((1 - m.after / m.before) * 100);
  return {
    ...m,
    beforeText: text(m.before, m.unit, m.digits),
    afterText: text(m.after, m.unit, m.digits),
    /** "−43%" with a real minus sign. */
    percent: `−${cut}%`,
    /** "12.7×" */
    times: `${ratio.toFixed(1)}×`,
    /** "10×", for a sentence. Always rounded down. */
    timesFloor: `${Math.floor(ratio)}×`,
    /** The figure this one is shown with: a cut for things that shrank, a factor for things that grew. */
    headline: m.better === "higher" ? `${ratio.toFixed(1)}×` : `−${cut}%`,
  };
};
const count = (m: Count) => {
  const valueText = text(m.value, m.unit, m.digits);
  return { ...m, valueText, headline: m.of === undefined ? valueText : `${valueText} of ${text(m.of, m.unit, m.digits)}` };
};

export type Metric = ReturnType<typeof change>;
export type Figure = ReturnType<typeof count>;
export const n = Object.fromEntries(Object.entries(raw as Record<string, Change | Count>).map(([k, m]) => [k, "value" in m ? count(m) : change(m)])) as {
  [K in Key]: (typeof raw)[K] extends { value: number } ? Figure : Metric;
};
