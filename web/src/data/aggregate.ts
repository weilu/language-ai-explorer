import type { Language } from "./types";

// Measured means both a word count and a speaker estimate, zero included; the
// log-scale chart plots only the positive ones (`plottable`).
export const isMeasured = (l: Language) => l.words !== null && l.speakers !== null;
