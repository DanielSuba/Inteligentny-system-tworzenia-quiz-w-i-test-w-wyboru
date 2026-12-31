import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { GenQuestion } from "@/api/generation";
import type { QuestionIn } from "@/api/quizzes";
import { Highlighted } from "@/components/generation/Highlighted";
import { ParsedAnswers } from "@/components/generation/ParsedAnswers";
import { ParsedMedia } from "@/components/generation/ParsedMedia";
import { fromGenerated, toPayload, validate, type Draft } from "@/components/quiz/draft";
import { QuestionEditor } from "@/components/quiz/QuestionEditor";
import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/utils";

type Props = {
  g: GenQuestion;
  onAccept: (edited?: QuestionIn) => Promise<void>;
  onReject: () => Promise<void>;
  onImage?: (ok: boolean) => void; // czy obraz z linku wczytal sie w przegladarce
  onRegenerate?: () => Promise<void>; // brak: pytanie z pliku, nie da sie powtorzyc
};

// jedno wygenerowane pytanie: tresc, oznaczenia z automatycznych sprawdzen, decyzja recenzenta
export function GeneratedCard({ g, onAccept, onReject, onRegenerate, onImage }: Props) {
  const { t } = useTranslation(["generate", "quiz"]);
  const [editing, setEditing] = useState<Draft | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const p = g.parsed;
  const done = g.status !== "pending";

  // obraz z linku moze nie dzialac dopiero w przegladarce: wtedy pytanie traktujemy jak bez mediow
  const [broken, setBroken] = useState(false);
  const image = p.media?.item?.kind === "image" ? p.media.item.url : null;
  useEffect(() => {
    if (!image) return;
    const img = new Image();
    const report = (ok: boolean) => {
      setBroken(!ok);
      onImage?.(ok);
    };
    img.onload = () => report(true);
    img.onerror = () => report(false);
    img.src = image;
    return () => {
      img.onload = img.onerror = null;
    };
    // onImage zmienia sie przy kazdym rysowaniu strony, a obraz wystarczy sprawdzic raz
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [image]);
  const draft = () => ({ ...fromGenerated(p), ...(broken && { media: null }) });

  async function run(action: () => Promise<void>) {
    setBusy(true);
    try {
      await action();
    } finally {
      setBusy(false);
    }
  }

  if (editing) {
    return (
      <li className="border-b border-line py-4">
        <QuestionEditor
          draft={editing}
          onChange={setEditing}
          saving={busy}
          msg={err ? { kind: "error", text: err } : null}
          saveLabel={t("review.acceptEdited")}
          onSave={() => {
            const bad = validate(editing);
            if (bad) return setErr(t(`quiz:${bad}`));
            run(() => onAccept(toPayload(editing)));
          }}
          onDuplicate={() => null}
          onDelete={() => setEditing(null)}
          deleteLabel={t("review.cancel")}
        />
      </li>
    );
  }

  return (
    <li className={cn("flex flex-col gap-3 border-b border-line py-4", done && "opacity-60")}>
      <div className="flex flex-wrap items-baseline gap-2">
        <span className="font-pixel text-[12px] text-mut">{g.idx + 1}.</span>
        <span className="text-sm text-mut">
          {t(`quiz:types.${p.type}`)}
          {p.bloomLevel &&
            ` · ${t(`review.bloom.${p.bloomLevel}`, { defaultValue: p.bloomLevel })}`}
          {p.category && ` · ${p.category}`}
        </span>
        {done && <span className="pixel text-acc">{t(`review.status_${g.status}`)}</span>}
      </div>
      <p className="text-lg font-bold">{p.question}</p>

      {p.media && <ParsedMedia media={p.media} broken={broken} />}
      <ParsedAnswers p={p} />
      {p.explanation && <p className="text-sm text-mut">{p.explanation}</p>}

      <div className="flex flex-wrap gap-2 text-sm">
        {g.grounded === true && (
          <span className="border border-ok px-2 text-ok">{t("review.quoteFound")}</span>
        )}
        {g.grounded === false && (
          <span className="border-2 border-bad px-2 font-bold text-bad">
            {t("review.quoteMissing")}
          </span>
        )}
        {g.duplicateOf && (
          <span className="border border-acc px-2 text-acc">
            {t("review.duplicate", { q: g.duplicateOf })}
          </span>
        )}
        {g.validationErrors.length > 0 && (
          <span className="border border-bad px-2 text-bad" title={g.validationErrors.join("; ")}>
            {t("review.invalid")}: {g.validationErrors.join("; ")}
          </span>
        )}
      </div>

      {g.chunkText && (
        <details>
          <summary className="cursor-pointer text-sm text-mut hover:text-fg">
            {t("review.source")}
          </summary>
          <p className="mt-2 max-h-60 overflow-auto border-l-2 border-line pl-3 text-sm whitespace-pre-line text-mut">
            <Highlighted text={g.chunkText} quote={p.sourceQuote ?? ""} />
          </p>
        </details>
      )}
      {!g.chunkText && p.sourceQuote && (
        <p className="text-sm text-mut">
          {t("review.quote")}: „{p.sourceQuote}”
        </p>
      )}

      {!done && (
        <div className="flex flex-wrap gap-2">
          <Button
            busy={busy}
            disabled={g.validationErrors.length > 0}
            onClick={() => run(() => (broken ? onAccept(toPayload(draft())) : onAccept()))}
          >
            {t("review.accept")}
          </Button>
          <Button variant="secondary" onClick={() => setEditing(draft())}>
            {t("review.edit")}
          </Button>
          {onRegenerate && (
            <Button variant="secondary" busy={busy} onClick={() => run(onRegenerate)}>
              {t("review.regenerate")}
            </Button>
          )}
          <Button variant="ghost" className="hover:text-bad" onClick={() => run(onReject)}>
            {t("review.reject")}
          </Button>
        </div>
      )}
    </li>
  );
}
