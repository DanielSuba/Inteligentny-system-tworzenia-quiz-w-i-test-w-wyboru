import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { startJudge, type ExperimentDetail, type ModelRef } from "@/api/research";
import { getModels, type Model } from "@/api/security";
import { ModelChecks } from "@/components/research/ModelChecks";
import { Progress } from "@/components/research/ui";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";

type Props = { exp: ExperimentDetail; act: (a: () => Promise<unknown>) => Promise<void> };

// sedzia AI: wybor 1-2 modeli, postep, ostrzezenie gdy sedzia sam jest testowany
export function JudgePanel({ exp, act }: Props) {
  const { t } = useTranslation("research");
  const [models, setModels] = useState<Model[]>([]);
  const [chosen, setChosen] = useState<ModelRef[]>(() =>
    exp.judges.map((j) => ({ provider: j.provider, model: j.model })),
  );
  const running = exp.status === "running";

  useEffect(() => {
    getModels()
      .then(setModels)
      .catch(() => setModels([]));
  }, []);

  const tested = chosen.some((c) =>
    exp.config.models.some((m) => m.provider === c.provider && m.model === c.model),
  );
  const total = exp.questions + exp.controls;

  return (
    <>
      <p className="text-sm text-mut">{t("judge.hint")}</p>
      {exp.judges.map((j) => (
        <div key={`${j.provider}::${j.model}`} className="flex flex-col gap-1">
          <p>
            {j.model}{" "}
            <span className="text-sm text-mut">
              {t("judge.progress", {
                done: j.done,
                total: exp.questions,
                controls: j.controlsDone,
                allControls: exp.controls,
              })}
            </span>
          </p>
          <Progress done={j.done + j.controlsDone} total={total} />
        </div>
      ))}
      {!running && (
        <>
          <ModelChecks models={models} chosen={chosen} max={2} onChange={setChosen} />
          {tested && <Notice kind="info">{t("judge.tested")}</Notice>}
          {exp.controls === 0 && <Notice kind="info">{t("judge.noControls")}</Notice>}
          <Button
            className="self-start"
            disabled={!chosen.length}
            onClick={() => act(() => startJudge(exp.id, chosen))}
          >
            {t("judge.start")}
          </Button>
          {chosen.length > 0 && (
            <p className="text-sm text-mut">{t("judge.calls", { n: chosen.length * total })}</p>
          )}
        </>
      )}
    </>
  );
}
