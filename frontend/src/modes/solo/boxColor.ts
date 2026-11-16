// kolor pudelka: od czerwonego (pudelko 1) przez akcent do zielonego (ostatnie); 0 = niewidziane
export function boxColor(box: number, boxes: number): string {
  if (box <= 0) return "var(--line)";
  const t = boxes > 1 ? (box - 1) / (boxes - 1) : 1;
  if (t <= 0.5) return `color-mix(in srgb, var(--acc) ${Math.round(t * 200)}%, var(--bad))`;
  return `color-mix(in srgb, var(--ok) ${Math.round((t - 0.5) * 200)}%, var(--acc))`;
}

// opanowane: dwa najwyzsze pudelka (przy 2-3 pudelkach tylko najwyzsze), jak w backendzie
export const masteredFrom = (boxes: number) => (boxes >= 4 ? boxes - 1 : boxes);
