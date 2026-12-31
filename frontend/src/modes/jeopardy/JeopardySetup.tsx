import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { createJeopardy, getBoard, type BoardCategory, type BoardDraft } from "@/api/jeopardy";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { BoardEditor } from "@/modes/jeopardy/BoardEditor";
import { DEFAULTS } from "@/modes/jeopardy/commands";
import { boardError, toggleTopic } from "@/modes/jeopardy/layout";
import { SettingsForm } from "@/modes/jeopardy/SettingsForm";
import { TopicPicker } from "@/modes/jeopardy/TopicPicker";

type Props = { quizId: string; token: string | null };

// przed gra: plansza i zasady, potem utworzenie pokoju
export function JeopardySetup({ quizId, token }: Props) {
  const { t } = useTranslation("jeopardy");
  const navigate = useNavigate();
  const [draft, setDraft] = useState<BoardDraft | null>(null);
  const [cats, setCats] = useState<BoardCategory[]>([]);
  const [settings, setSettings] = useState(DEFAULTS);
  const [tried, setTried] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getBoard(quizId, token)
      .then((d) => {
        setDraft(d);
        setCats(d.categories);
      })
      .catch((e) => setError(errorText(e)));
  }, [quizId, token]);

  async function rebuild() {
    if (!window.confirm(t("editor.rebuildConfirm"))) return;
    try {
      setCats((await getBoard(quizId, token, true)).categories);
    } catch (e) {
      setError(errorText(e));
    }
  }

  // tematy z kolejnego quizu; jedyny temat od razu trafia na plansze
  async function addQuiz(id: string) {
    const more = await getBoard(id, null, true);
    setDraft(
      (d) =>
        d && {
          ...d,
          topics: [...d.topics, ...more.topics],
          questions: [...d.questions, ...more.questions],
        },
    );
    // nietkniety podzial "Kategoria 1, 2..." dostaje nazwy z tytulem quizu
    const auto = draft && !draft.saved && draft.topics.length === 1 && cats === draft.categories;
    const base = auto ? toggleTopic([], draft.topics[0]) : null;
    setCats((c) =>
      more.topics.length === 1 ? toggleTopic(base ?? c, more.topics[0]) : (base ?? c),
    );
  }

  const bad = boardError(cats);

  async function create() {
    setTried(true);
    setError("");
    if (bad) return;
    setBusy(true);
    try {
      const res = await createJeopardy({ quizId, token, settings, board: { categories: cats } });
      navigate(`/host/${res.code}`);
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  if (!draft)
    return error ? (
      <Notice kind="error">{error}</Notice>
    ) : (
      <p className="pixel text-mut">{t("common:loading")}</p>
    );

  return (
    <div className="flex flex-col gap-6">
      <TopicPicker cats={cats} topics={draft.topics} onChange={setCats} onAddQuiz={addQuiz} />
      <section className="flex flex-col gap-4 border-t border-line pt-4">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="pixel mr-auto uppercase">{t("editor.title")}</h2>
          <Button variant="ghost" onClick={rebuild}>
            {t("editor.rebuild")}
          </Button>
        </div>
        <p className="text-sm text-mut">
          {t(draft.canSave ? "editor.hint" : "editor.hintForeign")}
        </p>
        <BoardEditor
          cats={cats}
          questions={draft.questions}
          showErrors={tried}
          onChange={setCats}
        />
      </section>
      <section className="flex flex-col gap-4 border-t border-line pt-4">
        <h2 className="pixel uppercase">{t("settings.title")}</h2>
        <SettingsForm value={settings} onChange={setSettings} />
      </section>
      {tried && bad && <Notice kind="error">{t(`editor.${bad}`)}</Notice>}
      {error && <Notice kind="error">{error}</Notice>}
      <Button className="self-start" onClick={create} busy={busy}>
        {t("create")}
      </Button>
    </div>
  );
}
