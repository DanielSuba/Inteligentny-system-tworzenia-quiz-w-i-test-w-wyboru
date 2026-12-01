import { useTranslation } from "react-i18next";
import type { Option } from "@/api/quizzes";
import { answerColor } from "@/components/quiz/answerLook";
import type { Draft } from "@/components/quiz/draft";
import { PixelIcon } from "@/components/ui/PixelIcon";
import { cn } from "@/lib/utils";

const MAX_BUCKETS = 6;
const MAX_ITEMS = 16;
const SCORINGS = ["all", "penalty", "perItem"] as const;

type Props = { draft: Draft; onChange: (p: Partial<Draft>) => void };

const inputCls =
  "min-w-0 flex-1 border border-line bg-surf2 px-3 py-2 shadow-ring outline-none focus:border-acc";

// dopasowanie: wiadra (2-6), elementy (2-16) z wiadrem albo jako pulapka, zasady oceny
export function MatchEditor({ draft, onChange }: Props) {
  const { t } = useTranslation("quiz");
  const { buckets, options } = draft;

  const setBucket = (i: number, name: string) =>
    onChange({ buckets: buckets.map((b, j) => (j === i ? name : b)) });

  // usuniecie wiadra: jego elementy staja sie pulapkami, dalsze wiadra przesuwaja numer
  function removeBucket(i: number) {
    onChange({
      buckets: buckets.filter((_, j) => j !== i),
      options: options.map((o) => ({
        ...o,
        bucket: o.bucket == null || o.bucket === i ? null : o.bucket > i ? o.bucket - 1 : o.bucket,
      })),
    });
  }

  const setItem = (i: number, p: Partial<Option>) =>
    onChange({ options: options.map((o, j) => (j === i ? { ...o, ...p } : o)) });

  return (
    <div className="flex flex-col gap-5">
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-sm text-mut">{t("match.buckets")}</legend>
        {buckets.map((b, i) => (
          <div key={i} className="flex items-center gap-2">
            <i className="block size-3 shrink-0" style={{ background: answerColor(i) }} />
            <input
              value={b}
              maxLength={100}
              onChange={(e) => setBucket(i, e.target.value)}
              aria-label={t("match.bucket", { n: i + 1 })}
              className={inputCls}
            />
            {buckets.length > 2 && (
              <button
                onClick={() => removeBucket(i)}
                aria-label={t("match.removeBucket", { n: i + 1 })}
                className="p-2 text-mut hover:text-bad"
              >
                <PixelIcon name="close" scale={1} />
              </button>
            )}
          </div>
        ))}
        {buckets.length < MAX_BUCKETS && (
          <button
            onClick={() => onChange({ buckets: [...buckets, ""] })}
            className="self-start px-1 py-1 text-sm text-acc hover:underline"
          >
            + {t("match.addBucket")}
          </button>
        )}
      </fieldset>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-sm text-mut">{t("match.items")}</legend>
        {options.map((o, i) => (
          <div key={i} className="flex flex-wrap items-center gap-2 sm:flex-nowrap">
            <input
              value={o.text}
              maxLength={200}
              onChange={(e) => setItem(i, { text: e.target.value })}
              aria-label={t("match.item", { n: i + 1 })}
              className={inputCls}
            />
            <select
              value={o.bucket ?? ""}
              onChange={(e) =>
                setItem(i, { bucket: e.target.value === "" ? null : Number(e.target.value) })
              }
              aria-label={t("match.itemBucket", { n: i + 1 })}
              className="border border-line bg-surf2 px-2 py-2 shadow-ring"
            >
              {buckets.map((b, j) => (
                <option key={j} value={j}>
                  {b || t("match.bucket", { n: j + 1 })}
                </option>
              ))}
              <option value="">{t("match.trap")}</option>
            </select>
            {options.length > 2 && (
              <button
                onClick={() => onChange({ options: options.filter((_, j) => j !== i) })}
                aria-label={t("match.removeItem", { n: i + 1 })}
                className="p-2 text-mut hover:text-bad"
              >
                <PixelIcon name="close" scale={1} />
              </button>
            )}
          </div>
        ))}
        {options.length < MAX_ITEMS && (
          <button
            onClick={() =>
              onChange({ options: [...options, { text: "", isCorrect: false, bucket: 0 }] })
            }
            className="self-start px-1 py-1 text-sm text-acc hover:underline"
          >
            + {t("match.addItem")}
          </button>
        )}
        <p className="text-sm text-mut">{t("match.trapHint")}</p>
      </fieldset>

      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1 text-sm text-mut">{t("match.scoring")}</legend>
        <div role="group" className="flex flex-wrap gap-2">
          {SCORINGS.map((s) => (
            <button
              key={s}
              aria-pressed={draft.matchScoring === s}
              onClick={() => onChange({ matchScoring: s })}
              className={cn(
                "border px-3 py-1.5 text-sm",
                draft.matchScoring === s
                  ? "border-acc bg-surf2 text-acc"
                  : "border-line text-mut hover:text-fg",
              )}
            >
              {t(`match.scoring_${s}`)}
            </button>
          ))}
        </div>
        <p className="text-sm text-mut">{t(`match.scoringHint_${draft.matchScoring}`)}</p>
        <div className="flex flex-wrap gap-4">
          <label className="flex items-center gap-2 text-sm">
            {t("match.maxErrors")}
            <input
              type="number"
              min={0}
              max={Math.max(0, options.length - 1)}
              value={draft.maxErrors}
              onChange={(e) => onChange({ maxErrors: Math.max(0, Number(e.target.value) || 0) })}
              className="w-20 border border-line bg-surf2 px-2 py-1 shadow-ring"
            />
          </label>
          {draft.matchScoring === "penalty" && (
            <label className="flex items-center gap-2 text-sm">
              {t("match.penalty")}
              <input
                type="number"
                min={5}
                max={100}
                step={5}
                value={draft.penalty}
                onChange={(e) => onChange({ penalty: Number(e.target.value) || 25 })}
                className="w-20 border border-line bg-surf2 px-2 py-1 shadow-ring"
              />
              %
            </label>
          )}
        </div>
      </fieldset>
    </div>
  );
}
