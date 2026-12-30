import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  addControl,
  autoControls,
  deleteControl,
  listControls,
  type Control,
  type ErrorType,
  type ExperimentDetail,
} from "@/api/research";
import { ParsedAnswers } from "@/components/generation/ParsedAnswers";
import { emptyDraft, toPayload, validate, type Draft } from "@/components/quiz/draft";
import { QuestionEditor } from "@/components/quiz/QuestionEditor";
import { select } from "@/components/research/ui";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

const kinds: ErrorType[] = ["two_correct", "wrong_answer", "off_source", "bad_distractor"];

type Props = { exp: ExperimentDetail; onChanged: () => Promise<unknown> };

// pytania celowo bledne: automatyczne i dopisane recznie, z mozliwoscia usuniecia nieudanych
export function ControlsPanel({ exp, onChanged }: Props) {
  const { t } = useTranslation("research");
  const [items, setItems] = useState<Control[]>([]);
  const [error, setError] = useState("");
  const [adding, setAdding] = useState(false);

  useEffect(() => {
    listControls(exp.id)
      .then(setItems)
      .catch((e) => setError(errorText(e)));
  }, [exp.id]);

  async function run(action: () => Promise<unknown>) {
    setError("");
    try {
      await action();
      setItems(await listControls(exp.id));
    } catch (e) {
      setError(errorText(e));
    }
    await onChanged();
  }

  return (
    <>
      <p className="text-sm text-mut">{t("controls.hint")}</p>
      {items.length > 0 && (
        <details>
          <summary className="cursor-pointer text-sm text-mut hover:text-fg">
            {t("controls.show", { n: items.length })}
          </summary>
          <ul className="flex flex-col">
            {items.map((c) => (
              <li
                key={c.id}
                className="flex flex-col gap-2 border-b border-dashed border-line py-3"
              >
                <div className="flex flex-wrap items-baseline gap-3 text-sm">
                  <span className="text-acc">{t(`controls.${c.errorType}`)}</span>
                  <span className="min-w-0 flex-1 truncate text-mut">{c.note}</span>
                  <button
                    onClick={() => run(() => deleteControl(exp.id, c.id))}
                    className="text-mut hover:text-bad"
                  >
                    {t("delete")}
                  </button>
                </div>
                <p className="font-bold">{c.parsed.question}</p>
                <ParsedAnswers p={c.parsed} />
              </li>
            ))}
          </ul>
        </details>
      )}
      {error && <Notice kind="error">{error}</Notice>}
      {adding ? (
        <ManualControl
          exp={exp}
          onClose={() => setAdding(false)}
          onSave={async (data) => {
            await run(() => addControl(exp.id, data));
            setAdding(false);
          }}
        />
      ) : (
        <div className="flex flex-wrap gap-3">
          <Button variant="secondary" onClick={() => run(() => autoControls(exp.id, 20))}>
            {t("controls.auto")}
          </Button>
          <Button variant="secondary" onClick={() => setAdding(true)}>
            {t("controls.manual")}
          </Button>
        </div>
      )}
    </>
  );
}

type ManualProps = {
  exp: ExperimentDetail;
  onClose: () => void;
  onSave: (data: Parameters<typeof addControl>[1]) => Promise<void>;
};

// reczne pytanie kontrolne: rodzaj bledu, zrodlo i zwykly formularz pytania
function ManualControl({ exp, onClose, onSave }: ManualProps) {
  const { t } = useTranslation(["research", "quiz"]);
  const labels = { yes: t("quiz:editor.true"), no: t("quiz:editor.false") };
  const [draft, setDraft] = useState<Draft>(() => emptyDraft("single", labels));
  const [errorType, setErrorType] = useState<ErrorType>("two_correct");
  const [sourceKey, setSourceKey] = useState(exp.sources[0].key);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  async function save() {
    const bad = validate(draft);
    if (bad) return setMsg(t(`quiz:${bad}`));
    setSaving(true);
    await onSave({ errorType, sourceKey, note, question: toPayload(draft) });
  }

  return (
    <div className="flex flex-col gap-4 border border-line p-4 shadow-ring">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="flex flex-col gap-1.5 text-sm text-mut">
          {t("controls.kind")}
          <select
            className={select}
            value={errorType}
            onChange={(e) => setErrorType(e.target.value as ErrorType)}
          >
            {kinds.map((k) => (
              <option key={k} value={k}>
                {t(`controls.${k}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1.5 text-sm text-mut">
          {t("controls.source")}
          <select
            className={select}
            value={sourceKey}
            onChange={(e) => setSourceKey(e.target.value)}
          >
            {exp.sources.map((s) => (
              <option key={s.key} value={s.key}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <Field
        label={t("controls.note")}
        value={note}
        maxLength={300}
        hint={t("controls.noteHint")}
        onChange={(e) => setNote(e.target.value)}
      />
      <QuestionEditor
        draft={draft}
        onChange={setDraft}
        saving={saving}
        msg={msg ? { kind: "error", text: msg } : null}
        saveLabel={t("controls.save")}
        onSave={save}
        onDuplicate={() => null}
        onDelete={onClose}
        deleteLabel={t("cancel")}
      />
    </div>
  );
}
