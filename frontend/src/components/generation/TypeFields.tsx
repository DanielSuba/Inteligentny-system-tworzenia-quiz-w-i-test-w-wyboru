import { useTranslation } from "react-i18next";
import type { QType } from "@/api/quizzes";
import { chip } from "@/components/generation/chip";

type Props = {
  types: QType[];
  difficulty: number;
  onChange: (patch: { types?: QType[]; difficulty?: number }) => void;
};

const all: QType[] = ["single", "multi", "true_false", "open", "match"];

// wybor typow pytan (co najmniej jeden) i trudnosci
export function TypeFields({ types, difficulty, onChange }: Props) {
  const { t } = useTranslation(["generate", "quiz"]);

  function toggleType(ty: QType) {
    const next = types.includes(ty) ? types.filter((x) => x !== ty) : [...types, ty];
    if (next.length) onChange({ types: next });
  }

  return (
    <>
      <div className="flex flex-col gap-1.5">
        <span className="text-sm text-mut">{t("settings.types")}</span>
        <div className="flex flex-wrap gap-2">
          {all.map((ty) => (
            <button
              key={ty}
              aria-pressed={types.includes(ty)}
              onClick={() => toggleType(ty)}
              className={chip(types.includes(ty))}
            >
              {t(`quiz:types.${ty}`)}
            </button>
          ))}
        </div>
      </div>

      <div className="flex flex-col gap-1.5">
        <span className="text-sm text-mut">{t("settings.difficulty")}</span>
        <div className="flex flex-wrap gap-2">
          {[0, 1, 2, 3].map((d) => (
            <button
              key={d}
              aria-pressed={difficulty === d}
              onClick={() => onChange({ difficulty: d })}
              className={chip(difficulty === d)}
            >
              {d === 0 ? t("settings.mixed") : t(`quiz:editor.diff${d}`)}
            </button>
          ))}
        </div>
      </div>
    </>
  );
}
