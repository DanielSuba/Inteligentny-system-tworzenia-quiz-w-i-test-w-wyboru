import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { listSources, type SourceDoc } from "@/api/generation";
import { createExperiment, estimateExperiment, type Estimate } from "@/api/research";
import { getModels, type Model } from "@/api/security";
import { MaterialsPicker } from "@/components/generation/MaterialsPicker";
import {
  emptyForm,
  missingIn,
  sourceRows,
  toExperiment,
  type Form,
  type Lang,
} from "@/components/research/form";
import { ModelChecks } from "@/components/research/ModelChecks";
import { PlanFields } from "@/components/research/PlanFields";
import { Section } from "@/components/research/ui";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

// nowy eksperyment: zrodla, modele, strategie, szacunek; utworzenie jeszcze niczego nie uruchamia
export function ExperimentNewPage() {
  const { t } = useTranslation("research");
  const navigate = useNavigate();
  const [docs, setDocs] = useState<SourceDoc[]>([]);
  const [models, setModels] = useState<Model[]>([]);
  const [form, setForm] = useState<Form>(emptyForm);
  const [est, setEst] = useState<Estimate | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    Promise.all([listSources(), getModels()])
      .then(([d, m]) => {
        setDocs(d);
        setModels(m);
      })
      .catch((e) => setError(errorText(e)));
  }, []);

  const patch = (p: Partial<Form>) => setForm((f) => ({ ...f, ...p }));
  const missing = missingIn(form);
  const complete = missing.every((m) => m === "name");

  // szacunek liczby zadan i kosztu po zmianie ustawien (nazwa nie jest do tego potrzebna)
  useEffect(() => {
    if (!complete) return;
    const timer = setTimeout(() => {
      estimateExperiment({ ...toExperiment(form), name: form.name.trim() || "-" })
        .then(setEst)
        .catch(() => setEst(null));
    }, 400);
    return () => clearTimeout(timer);
  }, [form, complete]);

  async function create() {
    setChecked(true);
    if (missing.length) return;
    setBusy(true);
    setError("");
    try {
      const exp = await createExperiment(toExperiment(form));
      navigate(`/research/${exp.id}`);
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/research" className="text-sm text-mut hover:text-fg">
          ← {t("title")}
        </Link>
        <h1 className="pixel mr-auto uppercase">{t("new")}</h1>
      </div>

      <Field
        label={t("form.name")}
        value={form.name}
        maxLength={120}
        error={checked && missing.includes("name") ? t("missing.name") : undefined}
        onChange={(e) => patch({ name: e.target.value })}
      />
      <Field
        multiline
        label={t("form.description")}
        value={form.description}
        maxLength={1000}
        hint={t("form.descriptionHint")}
        onChange={(e) => patch({ description: e.target.value })}
      />

      <Section title={t("form.sources")}>
        <p className="text-sm text-mut">{t("form.sourcesHint")}</p>
        <MaterialsPicker
          docs={docs}
          selected={form.docIds}
          onSelect={(docIds) => patch({ docIds })}
          onDocs={setDocs}
          error={checked && missing.includes("sources") ? t("missing.sources") : undefined}
        />
        <Field
          multiline
          label={t("form.topics")}
          value={form.topics}
          hint={t("form.topicsHint")}
          onChange={(e) => patch({ topics: e.target.value })}
        />
        <Languages form={form} docs={docs} onChange={patch} />
      </Section>

      <Section title={t("form.models")}>
        <ModelChecks
          models={models}
          chosen={form.models}
          max={12}
          onChange={(next) => patch({ models: next })}
        />
        {models.some((m) => m.source === "local") && (
          <p className="text-sm text-mut">{t("form.localHint")}</p>
        )}
      </Section>

      <Section title={t("form.plan")}>
        <PlanFields form={form} models={models} onChange={patch} />
      </Section>

      <section className="flex flex-col gap-3 border-t border-line pt-5">
        {complete && est && <EstimateText est={est} />}
        {checked &&
          missing.map((m) => (
            <Notice key={m} kind="error">
              {t(`missing.${m}`)}
            </Notice>
          ))}
        {error && <Notice kind="error">{error}</Notice>}
        <Button className="self-start" onClick={create} busy={busy}>
          {t("form.create")}
        </Button>
        <p className="text-sm text-mut">{t("form.createHint")}</p>
      </section>
    </div>
  );
}

// jezyk pytan osobno dla kazdego zrodla
function Languages(props: { form: Form; docs: SourceDoc[]; onChange: (p: Partial<Form>) => void }) {
  const { t } = useTranslation("research");
  const { form } = props;
  const rows = sourceRows(form, props.docs);
  if (!rows.length) return null;
  return (
    <div className="flex flex-col gap-1">
      <span className="text-sm text-mut">{t("form.languages")}</span>
      {rows.map(({ key, name }) => (
        <label key={key} className="flex items-center gap-3">
          <select
            value={form.languages[key] ?? "pl"}
            onChange={(e) =>
              props.onChange({ languages: { ...form.languages, [key]: e.target.value as Lang } })
            }
            className="border border-line bg-surf2 px-2 py-1 text-sm outline-none focus:border-acc"
          >
            <option value="pl">PL</option>
            <option value="en">EN</option>
          </select>
          <span className="min-w-0 truncate">{name}</span>
        </label>
      ))}
    </div>
  );
}

function EstimateText({ est }: { est: Estimate }) {
  const { t, i18n } = useTranslation("research");
  const n = (v: number) => new Intl.NumberFormat(i18n.language).format(v);
  return (
    <div className="flex flex-col gap-1">
      <p>
        {t("estimate.size", {
          jobs: n(est.jobs),
          questions: n(est.questions),
          calls: n(est.calls),
        })}
      </p>
      <p className="text-sm text-mut">
        {t("estimate.tokens", { tin: n(est.tokensIn), tout: n(est.tokensOut) })} ·{" "}
        {est.costUsd === 0
          ? t("generate:settings.free")
          : est.costUsd != null
            ? t("generate:settings.cost", { c: est.costUsd.toFixed(2) })
            : t("estimate.unknown", { models: est.unknownPrices.join(", ") })}
      </p>
    </div>
  );
}
