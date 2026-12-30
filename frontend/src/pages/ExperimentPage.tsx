import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router";
import {
  control,
  csvUrl,
  deleteExperiment,
  getExperiment,
  type ExperimentDetail,
} from "@/api/research";
import { ControlsPanel } from "@/components/research/ControlsPanel";
import { JudgePanel } from "@/components/research/JudgePanel";
import { QuizPanel } from "@/components/research/QuizPanel";
import { ResultsPanel } from "@/components/research/ResultsPanel";
import { RunsTable } from "@/components/research/RunsTable";
import { SamplePanel } from "@/components/research/SamplePanel";
import { Progress, Section } from "@/components/research/ui";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

// jeden eksperyment: sterowanie, zadania, sedzia, zestaw kontrolny, slepa ocena, wyniki, eksport
export function ExperimentPage() {
  const { id = "" } = useParams();
  const { t } = useTranslation("research");
  const navigate = useNavigate();
  const [exp, setExp] = useState<ExperimentDetail | null>(null);
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState(false);

  const load = useCallback(
    () =>
      getExperiment(id)
        .then(setExp)
        .catch((e) => setError(errorText(e))),
    [id],
  );
  useEffect(() => {
    load();
  }, [load]);

  const running = exp?.status === "running";
  // po wstrzymaniu ostatnie zadanie jeszcze sie konczy, wiec tez odswiezamy
  const busy = running || !!exp?.runs.some((r) => r.status === "running");
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(load, 2000);
    return () => clearInterval(timer);
  }, [busy, load]);

  // wspolna obsluga akcji: blad pod naglowkiem, potem odswiezenie
  async function act(action: () => Promise<unknown>) {
    setError("");
    try {
      await action();
    } catch (e) {
      setError(errorText(e));
    }
    await load();
  }

  if (!exp)
    return error ? (
      <Notice kind="error">{error}</Notice>
    ) : (
      <p className="pixel text-mut">{t("common:loading")}</p>
    );

  const waiting = exp.runs.filter((r) => r.status === "queued").length;
  const judging = running && exp.activity === "judge";
  const hasQuestions = exp.questions > 0;

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-1">
        <Link to="/research" className="self-start text-sm text-mut hover:text-fg">
          ← {t("title")}
        </Link>
        <h1 className="text-xl font-bold">{exp.name}</h1>
        {exp.description && <p className="whitespace-pre-line text-mut">{exp.description}</p>}
      </header>

      <div className="flex flex-col gap-3">
        <p aria-live="polite">
          <span className="pixel text-acc">
            {t(judging ? "status.judging" : `status.${exp.status}`)}
          </span>{" "}
          · {t("jobs", { done: exp.jobsDone, total: exp.jobs })} ·{" "}
          {t("questions", { n: exp.questions })}
        </p>
        <Progress done={exp.jobsDone} total={exp.jobs} />
        {exp.error && (
          <Notice kind={exp.error === "judge_partial" ? "info" : "error"}>
            {t([`stopped.${exp.error}`, "stopped.server_error"])}
          </Notice>
        )}
        {exp.jobsFailed > 0 && !running && (
          <p className="text-sm text-mut">{t("failedJobs", { n: exp.jobsFailed })}</p>
        )}
        {error && <Notice kind="error">{error}</Notice>}
        <div className="flex flex-wrap items-center gap-3">
          {!running && waiting > 0 && (
            <Button onClick={() => act(() => control(id, "start"))}>
              {t(exp.status === "paused" ? "resume" : "start", { n: waiting })}
            </Button>
          )}
          {!running && exp.jobsFailed > 0 && exp.sample === 0 && (
            <Button variant="secondary" onClick={() => act(() => control(id, "retry"))}>
              {t("retry")}
            </Button>
          )}
          {running && (
            <Button variant="secondary" onClick={() => act(() => control(id, "pause"))}>
              {t("pause")}
            </Button>
          )}
          {!running && !confirm && (
            <button onClick={() => setConfirm(true)} className="text-sm text-mut hover:text-bad">
              {t("delete")}
            </button>
          )}
          {!running && confirm && (
            <span className="flex flex-wrap items-center gap-2 text-sm">
              {t("deleteConfirm")}
              <button
                onClick={() =>
                  deleteExperiment(id)
                    .then(() => navigate("/research"))
                    .catch((e) => setError(errorText(e)))
                }
                className="border border-bad px-2 py-0.5 text-bad"
              >
                {t("deleteYes")}
              </button>
              <button onClick={() => setConfirm(false)} className="text-mut hover:text-fg">
                {t("cancel")}
              </button>
            </span>
          )}
        </div>
      </div>

      <Section title={t("sections.runs")}>
        <RunsTable exp={exp} />
      </Section>
      {hasQuestions && (
        <>
          <Section title={t("sections.results")}>
            <ResultsPanel exp={exp} />
          </Section>
          <Section title={t("sections.controls")}>
            <ControlsPanel exp={exp} onChanged={load} />
          </Section>
          <Section title={t("sections.judge")}>
            <JudgePanel exp={exp} act={act} />
          </Section>
          <Section title={t("sections.sample")}>
            <SamplePanel exp={exp} act={act} />
          </Section>
          <Section title={t("sections.quiz")}>
            <QuizPanel exp={exp} />
          </Section>
        </>
      )}
      <Section title={t("sections.export")}>
        <p className="text-sm text-mut">{t("export.hint")}</p>
        <div className="flex flex-wrap gap-5">
          {(["questions", "calls", "controls"] as const).map((k) => (
            <a key={k} href={csvUrl(id, k)} className="text-acc hover:underline">
              {t(`export.${k}`)}
            </a>
          ))}
        </div>
      </Section>
    </div>
  );
}
