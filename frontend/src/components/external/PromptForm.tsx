import { useState } from "react";
import { useTranslation } from "react-i18next";
import { makePrompt, type PromptIn, type PromptOut } from "@/api/external";
import type { SourceDoc } from "@/api/generation";
import type { MediaKind } from "@/api/media";
import { chip } from "@/components/generation/chip";
import { MaterialsPicker } from "@/components/generation/MaterialsPicker";
import { TypeFields } from "@/components/generation/TypeFields";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { copyText, downloadText } from "@/lib/files";
import { cn } from "@/lib/utils";

type Props = {
  form: PromptIn;
  docs: SourceDoc[];
  onChange: (patch: Partial<PromptIn>) => void;
  onDocs: (docs: SourceDoc[]) => void;
};

const kinds: MediaKind[] = ["image", "audio", "video"];

const tab = (on: boolean) =>
  cn(
    "border-b-2 px-3 py-1.5",
    on ? "border-acc text-fg" : "border-transparent text-mut hover:text-fg",
  );

// krok 1: ustawienia pytan i gotowy prompt do skopiowania
export function PromptForm({ form, docs, onChange, onDocs }: Props) {
  const { t } = useTranslation(["external", "generate", "quiz"]);
  const [out, setOut] = useState<(PromptOut & { form: PromptIn }) | null>(null);
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState<boolean | null>(null);

  const material = form.mode === "material";
  const missing = material ? !form.documentIds.length : !form.topic.trim();
  const stale = out !== null && out.form !== form;

  async function build() {
    setChecked(true);
    if (missing) return;
    setBusy(true);
    setError("");
    setCopied(null);
    try {
      setOut({ ...(await makePrompt(form)), form });
    } catch (e) {
      setError(errorText(e));
    }
    setBusy(false);
  }

  return (
    <section className="flex flex-col gap-4 border-t border-line pt-5">
      <h2 className="pixel uppercase text-mut">{t("step1")}</h2>
      <div className="flex gap-1 border-b border-line" role="tablist">
        {(["topic", "material"] as const).map((mode) => (
          <button
            key={mode}
            type="button"
            role="tab"
            aria-selected={form.mode === mode}
            className={tab(form.mode === mode)}
            onClick={() => onChange({ mode })}
          >
            {t(`generate:source.${mode}`)}
          </button>
        ))}
      </div>
      {material ? (
        <>
          <MaterialsPicker
            docs={docs}
            selected={form.documentIds}
            onSelect={(documentIds) => onChange({ documentIds })}
            onDocs={onDocs}
            error={checked && missing ? t("generate:missing.docs") : undefined}
          />
          <Field
            label={t("generate:source.focus")}
            value={form.focus}
            maxLength={300}
            onChange={(e) => onChange({ focus: e.target.value })}
          />
        </>
      ) : (
        <Field
          label={t("generate:source.topicLabel")}
          value={form.topic}
          maxLength={300}
          onChange={(e) => onChange({ topic: e.target.value })}
          error={checked && missing ? t("generate:missing.topic") : undefined}
          hint={t("generate:source.topicHint")}
        />
      )}
      <Field
        label={t("categories")}
        value={form.categories}
        maxLength={300}
        onChange={(e) => onChange({ categories: e.target.value })}
        hint={t("categoriesHint")}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label={t("generate:settings.count")}
          type="number"
          min={1}
          max={60}
          value={form.count || ""}
          onChange={(e) =>
            onChange({ count: Math.min(60, Math.max(0, Math.floor(Number(e.target.value)))) })
          }
          onBlur={() => !form.count && onChange({ count: 1 })}
          hint={t("countHint")}
        />
        <label className="flex flex-col gap-1.5 text-sm text-mut">
          {t("generate:settings.language")}
          <select
            value={form.language}
            onChange={(e) => onChange({ language: e.target.value as "pl" | "en" })}
            className="w-full border border-line bg-surf2 px-3 py-2 text-base text-fg shadow-ring outline-none focus:border-acc"
          >
            <option value="pl">Polski</option>
            <option value="en">English</option>
          </select>
        </label>
      </div>
      <TypeFields types={form.types} difficulty={form.difficulty} onChange={onChange} />
      <div className="flex flex-col gap-1.5">
        <span className="text-sm text-mut">{t("media")}</span>
        <div className="flex flex-wrap gap-2">
          {kinds.map((k) => {
            const on = form.media.includes(k);
            return (
              <button
                key={k}
                type="button"
                aria-pressed={on}
                className={chip(on)}
                onClick={() =>
                  onChange({ media: on ? form.media.filter((x) => x !== k) : [...form.media, k] })
                }
              >
                {t(`quiz:media.${k}`)}
              </button>
            );
          })}
        </div>
        <span className="text-sm text-mut">{t("mediaHint")}</span>
      </div>

      {error && <Notice kind="error">{error}</Notice>}
      <Button
        className="self-start"
        variant={out && !stale ? "secondary" : "primary"}
        onClick={build}
        busy={busy}
      >
        {t("build")}
      </Button>

      {out && (
        <div className="flex flex-col gap-3">
          {stale && <Notice kind="info">{t("stale")}</Notice>}
          {out.usedChunks > 0 && (
            <p className="text-sm text-mut">
              {t("trimmed", { used: out.usedChunks, total: out.totalChunks })}
            </p>
          )}
          {out.form.mode === "material" && <p className="text-sm text-mut">{t("private")}</p>}
          <Field
            multiline
            readOnly
            rows={10}
            label={`${t("prompt")} (${t("tokens", { n: out.tokens })})`}
            value={out.prompt}
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button disabled={stale} onClick={async () => setCopied(await copyText(out.prompt))}>
              {t("copy")}
            </Button>
            <Button
              variant="secondary"
              disabled={stale}
              onClick={() => downloadText("prompt.txt", out.prompt)}
            >
              {t("download")}
            </Button>
            {copied !== null && !stale && (
              <span role="status" className={cn("text-sm", copied ? "text-ok" : "text-bad")}>
                {t(copied ? "copied" : "copyFailed")}
              </span>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
