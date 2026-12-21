import type { Language } from "./types";

// Measured means both a word count and a speaker estimate: the set the chart plots.
export const isMeasured = (l: Language) => l.plottable && l.words !== null && l.speakers !== null;
