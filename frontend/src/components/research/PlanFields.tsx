import { useTranslation } from "react-i18next";
import type { QType } from "@/api/quizzes";
import type { Model } from "@/api/security";
import { CriticFields } from "@/components/generation/CriticFields";
import { strategies } from "@/components/generation/strategies";
import type { Form } from "@/components/research/form";
import { Chip } from "@/components/research/ui";
import { Field } from "@/components/ui/Field";

const types: QType[] = ["single", "multi", "true_false", "open", "match"];

type Props = { form: Form; models: Model[]; onChange: (p: Partial<Form>) => void };

const toggle = <T,>(list: T[], v: T) =>
  list.includes(v) ? list.filter((x) => x !== v) : [...list, v];
const clamp = (v: string, max: number) => Math.min(max, Math.max(1, Number(v) || 1));

// strategie, liczba pytan i powtorzen, typy, trudnosc, temperatura (wspolne dla wszystkich modeli)
export function PlanFields({ form, models, onChange }: Props) {
  const { t } = useTranslation(["research", "generate", "quiz"]);
  return (
    <>
      <div className="flex flex-col gap-1.5">
        <span className="text-sm text-mut">{t("form.strategies")}</span>
        <div className="flex flex-wrap gap-2">
          {strategies.map((s) => (
            <Chip
              key={s}
              on={form.strategies.includes(s)}
              onClick={() => onChange({ strategies: toggle(form.strategies, s) })}
            >
              {t(`strategy.${s}`)}
            </Chip>
          ))}
        </div>
      </div>
      {form.strategies.includes("critic") && (
        <CriticFields
          critic={form.critic}
          rounds={form.rounds}
          models={models}
          onChange={onChange}
        />
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label={t("form.count")}
          type="number"
          min={1}
          max={50}
          value={form.count}
          onChange={(e) => onChange({ count: clamp(e.target.value, 50) })}
          hint={t("form.countHint")}
        />
        <Field
          label={t("form.repetitions")}
          type="number"
          min={1}
          max={5}
          value={form.repetitions}
          onChange={(e) => onChange({ repetitions: clamp(e.target.value, 5) })}
          hint={t("form.repetitionsHint")}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <span className="text-sm text-mut">{t("generate:settings.types")}</span>
        <div className="flex flex-wrap gap-2">
          {types.map((ty) => (
            <Chip
              key={ty}
              on={form.types.includes(ty)}
              onClick={() => {
                const next = toggle(form.types, ty);
                if (next.length) onChange({ types: next });
              }}
            >
              {t(`quiz:types.${ty}`)}
            </Chip>
          ))}
        </div>
      </div>
      <div className="flex flex-col gap-1.5">
        <span className="text-sm text-mut">{t("generate:settings.difficulty")}</span>
        <div className="flex flex-wrap gap-2">
          {[0, 1, 2, 3].map((d) => (
            <Chip key={d} on={form.difficulty === d} onClick={() => onChange({ difficulty: d })}>
              {d === 0 ? t("generate:settings.mixed") : t(`quiz:editor.diff${d}`)}
            </Chip>
          ))}
        </div>
      </div>
      <label className="flex flex-col gap-1.5 text-sm text-mut">
        {t("generate:settings.temperature", { v: form.temperature.toFixed(1) })}
        <input
          type="range"
          min={0}
          max={1.5}
          step={0.1}
          value={form.temperature}
          onChange={(e) => onChange({ temperature: Number(e.target.value) })}
          className="accent-[var(--acc)]"
        />
      </label>
    </>
  );
}
