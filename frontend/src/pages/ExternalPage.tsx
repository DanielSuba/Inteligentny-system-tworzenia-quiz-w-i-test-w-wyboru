import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import type { PromptIn } from "@/api/external";
import { listSources, type SourceDoc } from "@/api/generation";
import { getQuiz, type QuizDetail } from "@/api/quizzes";
import { FormatInfo } from "@/components/external/FormatInfo";
import { ImportForm } from "@/components/external/ImportForm";
import { PromptForm } from "@/components/external/PromptForm";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

// pytania z zewnetrznego czatu: prompt do skopiowania i wczytanie odpowiedzi
export function ExternalPage() {
  const { id = "" } = useParams();
  const { t } = useTranslation("external");
  const [quiz, setQuiz] = useState<QuizDetail | null>(null);
  const [docs, setDocs] = useState<SourceDoc[]>([]);
  const [error, setError] = useState("");
  const [form, setForm] = useState<PromptIn>({
    mode: "topic",
    documentIds: [],
    topic: "",
    focus: "",
    categories: "",
    count: 10,
    types: ["single"],
    difficulty: 0,
    media: [],
    language: "pl",
  });

  useEffect(() => {
    Promise.all([getQuiz(id), listSources()])
      .then(([q, d]) => {
        setQuiz(q);
        setDocs(d);
        setForm((f) => ({ ...f, language: q.language }));
      })
      .catch((e) => setError(errorText(e)));
  }, [id]);

  if (!quiz)
    return error ? (
      <Notice kind="error">{error}</Notice>
    ) : (
      <p className="pixel text-mut">{t("common:loading")}</p>
    );

  const material = form.mode === "material";
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <header className="flex flex-col gap-2">
        <Link to={`/quizzes/${id}/edit`} className="self-start text-sm text-mut hover:text-fg">
          ← {quiz.title}
        </Link>
        <h1 className="pixel uppercase">{t("title")}</h1>
        <p className="text-mut">{t("intro")}</p>
      </header>
      <PromptForm
        form={form}
        docs={docs}
        onChange={(patch) => setForm((f) => ({ ...f, ...patch }))}
        onDocs={setDocs}
      />
      <ImportForm
        quizId={id}
        documentIds={material ? form.documentIds : []}
        topic={material ? "" : form.topic}
      />
      <FormatInfo />
    </div>
  );
}
