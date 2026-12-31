import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router";
import {
  addQuestion,
  deleteQuestion,
  duplicateQuestion,
  getQuiz,
  reorderQuestions,
  updateQuestion,
  type QType,
  type Question,
  type QuizDetail,
} from "@/api/quizzes";
import { emptyDraft, toDraft, toPayload, validate, type Draft } from "@/components/quiz/draft";
import { DeleteQuizButton } from "@/components/quiz/DeleteQuizButton";
import { EditorSection } from "@/components/quiz/EditorSection";
import { EmptyQuizGuard } from "@/components/quiz/EmptyQuizGuard";
import { QuestionEditor } from "@/components/quiz/QuestionEditor";
import { QuestionList } from "@/components/quiz/QuestionList";
import { QuizModes } from "@/components/quiz/QuizModes";
import { QuizTests } from "@/modes/test/QuizTests";
import { QuizSettings } from "@/components/quiz/QuizSettings";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

const types: QType[] = ["single", "multi", "true_false", "open", "match"];
type Msg = { kind: "ok" | "error"; text: string } | null;

// edytor quizu: ustawienia, lista pytan i formularz wybranego pytania
export function QuizEditorPage() {
  const { id = "" } = useParams();
  const { t } = useTranslation("quiz");
  const navigate = useNavigate();
  const [quiz, setQuiz] = useState<QuizDetail | null>(null);
  const [loadError, setLoadError] = useState("");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [dirty, setDirty] = useState(false);
  const [msg, setMsg] = useState<Msg>(null);
  const [saving, setSaving] = useState(false);
  const [adding, setAdding] = useState(false);

  useEffect(() => {
    getQuiz(id)
      .then(setQuiz)
      .catch((e) => setLoadError(errorText(e)));
  }, [id]);

  // przed porzuceniem zmian pyta uzytkownika
  const canLeave = () => !dirty || window.confirm(t("editor.discard"));

  function open(d: Draft | null) {
    if (!canLeave()) return;
    setDraft(d);
    setDirty(false);
    setMsg(null);
    setAdding(false);
    // na telefonie formularz jest pod lista, wiec przewijamy do niego
    if (d && window.innerWidth < 1024) {
      setTimeout(() => document.getElementById("question-editor")?.scrollIntoView(), 0);
    }
  }

  function edit(d: Draft) {
    setDraft(d);
    setDirty(true);
    setMsg(null);
  }

  // zamienia pytanie na liscie na nowa wersje z serwera
  function putQuestion(q: Question, afterId?: string) {
    setQuiz((cur) => {
      if (!cur) return cur;
      const list = cur.questions.filter((x) => x.id !== q.id);
      const at = afterId
        ? list.findIndex((x) => x.id === afterId) + 1
        : cur.questions.findIndex((x) => x.id === q.id);
      list.splice(at < 0 ? list.length : at, 0, q);
      return { ...cur, questions: list, questionCount: list.length };
    });
  }

  // zapisuje pytanie (nowe albo istniejace)
  async function save() {
    if (!draft || !quiz) return;
    const bad = validate(draft);
    if (bad) return setMsg({ kind: "error", text: t(bad) });
    setSaving(true);
    try {
      const q = draft.id
        ? await updateQuestion(draft.id, toPayload(draft))
        : await addQuestion(quiz.id, toPayload(draft));
      putQuestion(q);
      setQuiz((cur) => (cur ? { ...cur, isDraft: false } : cur)); // quiz z pytaniem nie jest szkicem
      setDraft(toDraft(q));
      setDirty(false);
      setMsg({ kind: "ok", text: t("editor.saved") });
    } catch (e) {
      setMsg({ kind: "error", text: errorText(e) });
    }
    setSaving(false);
  }

  async function duplicate() {
    if (!draft?.id || !canLeave()) return;
    const copy = await duplicateQuestion(draft.id);
    putQuestion(copy, draft.id);
    setDraft(toDraft(copy));
    setDirty(false);
  }

  async function remove() {
    if (!draft || !quiz) return;
    if (draft.id) await removeQuestion(draft.id);
    else setDraft(null);
    setDirty(false);
  }

  // usuniecie pytania (z formularza albo z listy); otwarty formularz tego pytania sie zamyka
  async function removeQuestion(qid: string) {
    try {
      await deleteQuestion(qid);
    } catch (e) {
      return setMsg({ kind: "error", text: errorText(e) });
    }
    setQuiz((cur) => {
      if (!cur) return cur;
      const list = cur.questions.filter((q) => q.id !== qid);
      return { ...cur, questions: list, questionCount: list.length };
    });
    if (draft?.id === qid) {
      setDraft(null);
      setDirty(false);
    }
  }

  // nowa kolejnosc: najpierw na ekranie, potem zapis na serwerze
  async function reorder(ids: string[]) {
    if (!quiz) return;
    const byId = new Map(quiz.questions.map((q) => [q.id, q]));
    setQuiz({ ...quiz, questions: ids.map((x) => byId.get(x)!) });
    try {
      setQuiz(await reorderQuestions(quiz.id, ids));
    } catch (e) {
      setMsg({ kind: "error", text: errorText(e) });
    }
  }

  if (loadError) return <Notice kind="error">{loadError}</Notice>;
  if (!quiz) return <p className="pixel text-mut">{t("common:loading")}</p>;

  const labels = { yes: t("editor.true"), no: t("editor.false") };

  return (
    <div className="flex flex-col gap-6">
      <EmptyQuizGuard
        quizId={quiz.id}
        empty={quiz.isDraft && quiz.questions.length === 0}
        onKept={() => setQuiz((cur) => (cur ? { ...cur, isDraft: false } : cur))}
      />
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/quizzes" className="text-sm text-mut hover:text-fg">
          ← {t("settings.back")}
        </Link>
        <h1 className="mr-auto min-w-0 truncate text-xl font-bold">{quiz.title}</h1>
        <Link
          to={`/quizzes/${quiz.id}/generate`}
          className="border border-acc bg-acc px-3 py-1.5 text-sm font-bold text-accfg shadow-ring"
        >
          {t("generate:open")}
        </Link>
        <Link to={`/quizzes/${quiz.id}/external`} className="text-sm text-acc hover:underline">
          {t("external:open")}
        </Link>
        <Link to={`/quizzes/${quiz.id}/preview`} className="text-sm text-acc hover:underline">
          {t("list.preview")}
        </Link>
        <DeleteQuizButton
          id={quiz.id}
          title={quiz.title}
          onDeleted={() => navigate("/quizzes", { state: { deleted: true } })}
        />
      </div>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-8 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <div className="flex flex-col gap-6">
          <EditorSection id="questions" title={t("editor.questions")} defaultOpen>
            <QuestionList
              questions={quiz.questions}
              selected={draft?.id ?? null}
              newDraft={!!draft && !draft.id}
              onSelect={(qid) => open(toDraft(quiz.questions.find((q) => q.id === qid)!))}
              onReorder={reorder}
              onDelete={(qid) => void removeQuestion(qid)}
            />
            {adding ? (
              <div className="flex flex-wrap gap-2">
                {types.map((ty) => (
                  <Button key={ty} variant="secondary" onClick={() => open(emptyDraft(ty, labels))}>
                    {t(`types.${ty}`)}
                  </Button>
                ))}
              </div>
            ) : (
              <Button variant="secondary" className="self-start" onClick={() => setAdding(true)}>
                + {t("editor.add")}
              </Button>
            )}
          </EditorSection>
          <EditorSection id="settings" title={t("settings.title")}>
            <QuizSettings quiz={quiz} onSaved={setQuiz} />
          </EditorSection>
          <EditorSection id="modes" title={t("play:quizModes.title")}>
            <QuizModes quiz={quiz} />
          </EditorSection>
          <EditorSection id="tests" title={t("linktest:section")}>
            <QuizTests quizId={quiz.id} available={quiz.questions.length >= 5} />
          </EditorSection>
        </div>

        <div id="question-editor" className="scroll-mt-4 border-t border-line pt-4">
          {draft ? (
            <QuestionEditor
              key={draft.id ?? "new"}
              draft={draft}
              onChange={edit}
              onSave={save}
              onDuplicate={duplicate}
              onDelete={remove}
              saving={saving}
              msg={msg}
            />
          ) : (
            <p className="text-mut">{t("editor.pick")}</p>
          )}
        </div>
      </div>
    </div>
  );
}
