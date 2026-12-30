import { useTranslation } from "react-i18next";
import type { JobIn } from "@/api/generation";
import type { Model } from "@/api/security";

type Props = {
  critic: JobIn["critic"];
  rounds: number;
  models: Model[];
  onChange: (patch: { critic?: JobIn["critic"]; rounds?: number }) => void;
};

const select =
  "w-full border border-line bg-surf2 px-3 py-2 text-fg shadow-ring outline-none focus:border-acc";

// ustawienia strategii generator-krytyk: kto ocenia pytania i ile razy sa poprawiane
export function CriticFields({ critic, rounds, models, onChange }: Props) {
  const { t } = useTranslation("generate");

  function pick(value: string) {
    if (!value) return onChange({ critic: null });
    const [provider, model] = value.split("::");
    onChange({ critic: { provider, model } });
  }

  return (
    <div className="flex flex-col gap-1.5">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="flex flex-col gap-1.5 text-sm text-mut">
          {t("settings.criticModel")}
          <select
            value={critic ? `${critic.provider}::${critic.model}` : ""}
            onChange={(e) => pick(e.target.value)}
            className={select}
          >
            <option value="">{t("settings.criticSame")}</option>
            {models.map((m) => (
              <option key={`${m.provider}::${m.id}`} value={`${m.provider}::${m.id}`}>
                {m.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1.5 text-sm text-mut">
          {t("settings.rounds")}
          <select
            value={rounds}
            onChange={(e) => onChange({ rounds: Number(e.target.value) })}
            className={select}
          >
            <option value={1}>1</option>
            <option value={2}>2</option>
          </select>
        </label>
      </div>
      <p className="text-sm text-mut">{t("settings.strategyHint_critic")}</p>
    </div>
  );
}
