import { useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router";
import { playableQuizzes, playUrl } from "@/api/modes";
import { getShared, type Quiz } from "@/api/quizzes";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { tokenFromLink } from "@/lib/shareLink";

// wybor quizu do trybu: tylko zgodne (wlasne i publiczne) albo z linku udostepniania
export function PlayPickPage() {
  const { modeId = "" } = useParams();
  const { t } = useTranslation("play");
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [list, setList] = useState<{ quizzes: Quiz[]; hidden: number } | null>(null);
  const [link, setLink] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => {
      playableQuizzes(modeId, q.trim())
        .then(setList)
        .catch((e) => setError(errorText(e)));
    }, 250);
    return () => clearTimeout(timer);
  }, [modeId, q]);

  // link udostepniania: quiz musi byc dostepny w tym trybie
  async function openLink(e: FormEvent) {
    e.preventDefault();
    setError("");
    const token = tokenFromLink(link);
    if (!token) return setError(t("pick.badLink"));
    try {
      const quiz = await getShared(token);
      if (!quiz.modes.find((m) => m.id === modeId)?.available)
        return setError(t("pick.notForMode"));
      navigate(playUrl(modeId, quiz.id, token));
    } catch (err) {
      setError(errorText(err));
    }
  }

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <header className="flex flex-col gap-1">
        <Link to="/play" className="self-start text-sm text-mut hover:text-fg">
          ← {t("title")}
        </Link>
        <h1 className="pixel uppercase">
          {t(`modes.${modeId}.name`)} · {t("pick.title")}
        </h1>
      </header>

      <input
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder={t("pick.search")}
        aria-label={t("pick.search")}
        className="border border-line bg-surf2 px-3 py-2 shadow-ring outline-none focus:border-acc"
      />

      {error && <Notice kind="error">{error}</Notice>}
      {list && list.quizzes.length === 0 && <p className="text-mut">{t("pick.empty")}</p>}
      <ul className="flex flex-col">
        {list?.quizzes.map((quiz) => (
          <li key={quiz.id} className="border-b border-dashed border-line">
            <Link to={playUrl(modeId, quiz.id)} className="flex flex-col py-3 hover:text-acc">
              <span className="truncate font-bold">{quiz.title}</span>
              <span className="text-sm text-mut">
                {t("quiz:list.questions", { count: quiz.questionCount })} ·{" "}
                {quiz.isOwner ? t("pick.mine") : t("pick.by", { name: quiz.authorName })}
              </span>
            </Link>
          </li>
        ))}
      </ul>
      {list && list.hidden > 0 && (
        <p className="text-sm text-mut">{t("pick.hidden", { n: list.hidden })}</p>
      )}

      <form
        onSubmit={openLink}
        className="flex flex-col gap-2 border-t border-line pt-4 sm:flex-row sm:items-end"
      >
        <div className="flex-1">
          <Field label={t("pick.link")} value={link} onChange={(e) => setLink(e.target.value)} />
        </div>
        <Button type="submit" variant="secondary" disabled={!link.trim()}>
          {t("pick.linkGo")}
        </Button>
      </form>
    </div>
  );
}
