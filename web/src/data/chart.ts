const PADDING = 0.5;

// Log-axis range (in log10 units) that keeps every plotted value visible.
export function logRange(values: number[]): [number, number] {
  const positive = values.filter((v) => v > 0);
  if (positive.length === 0) return [3, 13];
  return [Math.log10(Math.min(...positive)) - PADDING, Math.log10(Math.max(...positive)) + PADDING];
}
