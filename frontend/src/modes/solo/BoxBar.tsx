import { useTranslation } from "react-i18next";
import type { LearnStats } from "@/api/learn";
import { boxColor } from "@/modes/solo/boxColor";

// pasek postepu: ile pytan w kazdym pudelku + procent opanowania
export function BoxBar({ stats }: { stats: LearnStats }) {
  const { t } = useTranslation("learn");
  const total = stats.total || 1;
  const n = stats.boxes.length - 1;
  const label = (b: number) => (b === 0 ? t("bar.new") : t("bar.box", { n: b }));
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-3">
        <span className="pixel uppercase text-mut">{t("bar.title")}</span>
        <span className="font-pixel text-[16px] text-acc">
          {t("bar.mastered", { pct: stats.masteredPct })}
        </span>
      </div>
      <div
        className="flex h-3 gap-0.5"
        role="img"
        aria-label={t("bar.aria", {
          boxes: stats.boxes.map((c, b) => `${label(b)}: ${c}`).join(", "),
        })}
      >
        {stats.boxes.map((c, b) =>
          c ? (
            <i
              key={b}
              style={{ flexGrow: c / total, background: boxColor(b, n) }}
              className="block"
            />
          ) : null,
        )}
      </div>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-mut">
        {stats.boxes.map((c, b) => (
          <li key={b} className="flex items-center gap-1.5">
            <i className="block size-2.5" style={{ background: boxColor(b, n) }} />
            {label(b)}: <span className="text-fg">{c}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
