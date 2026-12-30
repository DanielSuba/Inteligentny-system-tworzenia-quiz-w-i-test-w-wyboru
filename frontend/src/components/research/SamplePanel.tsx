import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { drawSample, type ExperimentDetail } from "@/api/research";
import { Progress } from "@/components/research/ui";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";

type Props = { exp: ExperimentDetail; act: (a: () => Promise<unknown>) => Promise<void> };

// proba do slepej oceny: losowanie, postep pierwszej i ponownej oceny, wejscie do oceniania
export function SamplePanel({ exp, act }: Props) {
  const { t } = useTranslation("research");
  const [size, setSize] = useState(() => Math.min(200, exp.questions));
  const [repeat, setRepeat] = useState(30);
  const generating = exp.runs.some((r) => r.status === "queued" || r.status === "running");

  return (
    <>
      <p className="text-sm text-mut">{t("sample.hint")}</p>
      {exp.sample > 0 && (
        <>
          <p>{t("sample.progress", { done: exp.rated, total: exp.sample })}</p>
          <Progress done={exp.rated} total={exp.sample} />
          {exp.resample > 0 && (
            <p className="text-sm text-mut">
              {t("sample.again", { done: exp.rerated, total: exp.resample })}
            </p>
          )}
          <Link
            to={`/research/${exp.id}/rate`}
            className="self-start border border-acc bg-acc px-4 py-2 font-bold text-accfg shadow-ring hover:brightness-110"
          >
            {t("sample.rate")}
          </Link>
        </>
      )}
      {exp.rated === 0 && (
        <>
          {(generating || exp.jobsFailed > 0) && (
            <Notice kind="info">{t("sample.unfinished")}</Notice>
          )}
          <div className="grid gap-4 sm:max-w-lg sm:grid-cols-2">
            <Field
              label={t("sample.size")}
              type="number"
              min={1}
              max={1000}
              value={size}
              onChange={(e) => setSize(Math.min(1000, Math.max(1, Number(e.target.value) || 1)))}
            />
            <Field
              label={t("sample.repeat")}
              type="number"
              min={0}
              max={100}
              value={repeat}
              onChange={(e) => setRepeat(Math.min(100, Math.max(0, Number(e.target.value) || 0)))}
            />
          </div>
          <Button
            variant="secondary"
            className="self-start"
            onClick={() => act(() => drawSample(exp.id, size, repeat))}
          >
            {t(exp.sample ? "sample.redraw" : "sample.draw")}
          </Button>
        </>
      )}
    </>
  );
}
