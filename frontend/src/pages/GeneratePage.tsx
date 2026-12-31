import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router";
import { estimate, listSources, startJob, type JobIn, type SourceDoc } from "@/api/generation";
import { getQuiz, type QuizDetail } from "@/api/quizzes";
import { getModels, type Model } from "@/api/security";
import { GenSettings } from "@/components/generation/GenSettings";
import { MaterialsPicker } from "@/components/generation/MaterialsPicker";
import { missingFields, showField } from "@/components/generation/validate";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { cn } from "@/lib/utils";

type Est = { tokensIn: number; tokensOut: number; costUsd: number | null };

// kreator generowania: zrodlo (material albo temat), ustawienia, szacunek kosztu, start
export function GeneratePage() {
  const { id = "" } = useParams();
  const { t } = useTranslation("generate");
  const navigate = useNavigate();
  const [quiz, setQuiz] = useState<QuizDetail | null>(null);
  const [docs, setDocs] = useState<SourceDoc[]>([]);
  const [models, setModels] = useState<Model[]>([]);
  const [est, setEst] = useState<Est | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [checked, setChecked] = useState(false); // po pierwszej probie startu pokazujemy braki
  const [form, setForm] = useState<JobIn>({
    quizId: id,
    provider: "",
    model: "",
    strategy: "few_shot",
    critic: null,
    rounds: 1,
    mode: "material",
    documentIds: [],
    topic: "",
    focus: "",
    count: 10,
    types: ["single"],
    difficulty: 0,
    language: "pl",
    temperature: 0.7,
  });

  useEffect(() => {
    Promise.all([getQuiz(id), listSources(), getModels()])
      .then(([q, d, m]) => {
        setQuiz(q);
        setDocs(d);
        setModels(m);
        setForm((f) => ({
          ...f,
          language: q.language,
          provider: m[0]?.provider ?? "",
          model: m[0]?.id ?? "",
        }));
      })
      .catch((e) => setError(errorText(e)));
  }, [id]);

  const missing = missingFields(form);
  const ready = missing.length === 0;
  const bad = (f: (typeof missing)[number]) => checked && missing.includes(f);

  // szacunek tokenow i kosztu odswiezany po zmianie ustawien
  useEffect(() => {
    if (!ready) return;
    const timer = setTimeout(() => {
      estimate(form)
        .then(setEst)
        .catch(() => setEst(null));
    }, 300);
    return () => clearTimeout(timer);
  }, [form, ready]);

  const patch = (p: Partial<JobIn>) => setForm((f) => ({ ...f, ...p }));

  async function start() {
    // brakujace pola: czerwona ramka, opis i przewiniecie do pierwszego
    if (!ready) {
      setChecked(true);
      showField(missing[0]);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const job = await startJob(form);
      navigate(`/generation/${job.id}`);
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  const tab = (on: boolean) =>
    cn(
      "border-b-2 px-3 py-1.5",
      on ? "border-acc text-fg" : "border-transparent text-mut hover:text-fg",
    );

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <Link to={`/quizzes/${id}/edit`} className="text-sm text-mut hover:text-fg">
          ← {quiz?.title ?? ""}
        </Link>
        <h1 className="pixel mr-auto uppercase">{t("title")}</h1>
        <Link to={`/quizzes/${id}/external`} className="text-sm text-acc hover:underline">
          {t("external:noKey")}
        </Link>
      </div>

      <section className="flex flex-col gap-4 border-t border-line pt-5">
        <h2 className="pixel uppercase text-mut">{t("source.title")}</h2>
        <div className="flex gap-1 border-b border-line" role="tablist">
          <button
            role="tab"
            aria-selected={form.mode === "material"}
            className={tab(form.mode === "material")}
            onClick={() => patch({ mode: "material" })}
          >
            {t("source.material")}
          </button>
          <button
            role="tab"
            aria-selected={form.mode === "topic"}
            className={tab(form.mode === "topic")}
            onClick={() => patch({ mode: "topic" })}
          >
            {t("source.topic")}
          </button>
        </div>
        {form.mode === "material" ? (
          <>
            <MaterialsPicker
              docs={docs}
              selected={form.documentIds}
              onSelect={(documentIds) => patch({ documentIds })}
              onDocs={setDocs}
              error={bad("docs") ? t("missing.docs") : undefined}
            />
            <Field
              label={t("source.focus")}
              value={form.focus}
              maxLength={300}
              onChange={(e) => patch({ focus: e.target.value })}
              hint={t("source.focusHint")}
            />
          </>
        ) : (
          <Field
            id="gen-topic"
            error={bad("topic") ? t("missing.topic") : undefined}
            label={t("source.topicLabel")}
            value={form.topic}
            maxLength={300}
            onChange={(e) => patch({ topic: e.target.value })}
            hint={t("source.topicHint")}
          />
        )}
      </section>

      <section className="flex flex-col gap-4 border-t border-line pt-5">
        <h2 className="pixel uppercase text-mut">{t("settings.title")}</h2>
        <GenSettings
          form={form}
          models={models}
          onChange={patch}
          modelError={bad("model") ? t("missing.model") : undefined}
        />
      </section>

      <section className="flex flex-col gap-3 border-t border-line pt-5">
        {ready && est && (
          <p className="text-sm text-mut">
            {t("settings.estimate", { tin: est.tokensIn, tout: est.tokensOut })} ·{" "}
            {est.costUsd === 0
              ? t("settings.free")
              : est.costUsd != null
                ? t("settings.cost", { c: est.costUsd })
                : t("settings.costUnknown")}
          </p>
        )}
        {checked && !ready && <Notice kind="error">{t("missing.summary")}</Notice>}
        {error && <Notice kind="error">{error}</Notice>}
        <Button className="self-start" onClick={start} busy={busy}>
          {t("settings.start")}
        </Button>
      </section>
    </div>
  );
}
