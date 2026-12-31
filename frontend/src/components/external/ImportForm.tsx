import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { fileErrors, importQuestions, type FileError } from "@/api/external";
import { FileErrors } from "@/components/external/FileErrors";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

type Props = { quizId: string; documentIds: string[]; topic: string };

const MAX_BYTES = 1_000_000;

// krok 2: odpowiedz czatu wklejona albo z pliku; po sprawdzeniu zwykla recenzja pytan
export function ImportForm({ quizId, documentIds, topic }: Props) {
  const { t } = useTranslation("external");
  const navigate = useNavigate();
  const fileRef = useRef<HTMLInputElement>(null);
  const [text, setText] = useState("");
  const [model, setModel] = useState("");
  const [busy, setBusy] = useState(false);
  const [missing, setMissing] = useState(false);
  const [error, setError] = useState("");
  const [bad, setBad] = useState<FileError[] | null>(null);

  function change(value: string) {
    setText(value);
    setMissing(false);
    setError("");
    setBad(null);
  }

  async function pick(file: File | undefined) {
    if (!file) return;
    if (file.size > MAX_BYTES) return setError(t("common:errors.import_too_large"));
    change(await file.text());
  }

  async function send() {
    if (!text.trim()) return setMissing(true);
    setBusy(true);
    setError("");
    setBad(null);
    try {
      const job = await importQuestions({ quizId, text, model, documentIds, topic });
      navigate(`/generation/${job.id}`);
    } catch (e) {
      const list = fileErrors(e);
      if (list) setBad(list);
      else setError(errorText(e));
      setBusy(false);
    }
  }

  return (
    <section className="flex flex-col gap-4 border-t border-line pt-5">
      <h2 className="pixel uppercase text-mut">{t("step2")}</h2>
      <Field
        multiline
        rows={8}
        spellCheck={false}
        label={t("answer")}
        hint={t("answerHint")}
        error={missing ? t("empty") : undefined}
        value={text}
        onChange={(e) => change(e.target.value)}
      />
      <input
        ref={fileRef}
        type="file"
        accept=".json,.txt,.md,application/json,text/plain"
        aria-label={t("file")}
        className="hidden"
        onChange={(e) => {
          pick(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      <Button
        variant="secondary"
        className="self-start"
        onClick={() => fileRef.current?.click()}
        disabled={busy}
      >
        {t("file")}
      </Button>
      <Field
        label={t("model")}
        hint={t("modelHint")}
        value={model}
        maxLength={120}
        onChange={(e) => setModel(e.target.value)}
      />
      {documentIds.length > 0 && (
        <p className="text-sm text-mut">{t("check", { n: documentIds.length })}</p>
      )}
      {bad && <FileErrors errors={bad} />}
      {busy && text.includes('"media"') && <p className="text-sm text-mut">{t("importing")}</p>}
      {error && <Notice kind="error">{error}</Notice>}
      <Button className="self-start" onClick={send} busy={busy}>
        {t("import")}
      </Button>
    </section>
  );
}
