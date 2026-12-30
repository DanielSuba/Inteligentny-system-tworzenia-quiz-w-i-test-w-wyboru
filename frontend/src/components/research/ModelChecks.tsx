import { useTranslation } from "react-i18next";
import type { ModelRef } from "@/api/research";
import type { Model } from "@/api/security";

type Props = {
  id?: string;
  models: Model[];
  chosen: ModelRef[];
  max: number;
  onChange: (next: ModelRef[]) => void;
};

// lista modeli do zaznaczenia (testowane modele albo sedziowie)
export function ModelChecks({ id, models, chosen, max, onChange }: Props) {
  const { t } = useTranslation("generate");
  const has = (m: Model) => chosen.some((c) => c.provider === m.provider && c.model === m.id);
  if (!models.length)
    return (
      <p id={id} className="text-sm text-bad">
        {t("settings.noModels")}
      </p>
    );
  return (
    <ul id={id} className="flex flex-col gap-1">
      {models.map((m) => (
        <li key={`${m.provider}::${m.id}`}>
          <label className="flex items-center gap-3 py-0.5">
            <input
              type="checkbox"
              className="size-4 accent-[var(--acc)]"
              checked={has(m)}
              disabled={!has(m) && chosen.length >= max}
              onChange={() =>
                onChange(
                  has(m)
                    ? chosen.filter((c) => c.provider !== m.provider || c.model !== m.id)
                    : [...chosen, { provider: m.provider, model: m.id }],
                )
              }
            />
            <span>{m.name}</span>
            <span className="text-sm text-mut">{t(`security:models.${m.source}`)}</span>
          </label>
        </li>
      ))}
    </ul>
  );
}
