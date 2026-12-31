import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { Notice } from "@/components/ui/Notice";
import { Board } from "@/modes/jeopardy/Board";
import { ClockView } from "@/modes/jeopardy/ClockView";
import { QuestionView } from "@/modes/jeopardy/QuestionView";
import { FinalRanking, Results } from "@/modes/jeopardy/Results";
import { Seats } from "@/modes/jeopardy/Seats";
import { TurnLine } from "@/modes/jeopardy/TurnLine";
import { Lobby } from "@/modes/kahoot/Lobby";
import { useGame } from "@/modes/kahoot/useGame";

// widok ekranu (telewizor, rzutnik): gra bez przyciskow i bez tajnych danych
export function ScreenPage() {
  const { code = "" } = useParams();
  const { t } = useTranslation("jeopardy");
  const { view, error, connected, serverNow } = useGame({ code, screen: true });

  if (error)
    return (
      <div className="p-6">
        <Notice kind="error">
          {t(`errors.${error}`, { defaultValue: t(`game:errors.${error}`) })}
        </Notice>
      </div>
    );
  if (!view || view.mode !== "jeopardy")
    return <p className="pixel p-6 text-mut">{t("common:loading")}</p>;

  const { phase } = view;
  return (
    <main className="mx-auto flex min-h-screen max-w-7xl flex-col gap-6 p-4 sm:p-8">
      <header className="flex flex-wrap items-baseline gap-x-6 border-b border-line pb-3">
        <h1 className="mr-auto min-w-0 truncate text-2xl font-bold">{view.title}</h1>
        <span className="font-pixel text-[24px] text-acc">
          {t("game:lobby.code")} {view.code}
        </span>
      </header>
      {!connected && <Notice kind="info">{t("game:play.reconnecting")}</Notice>}
      {phase === "lobby" && <Lobby view={view} isHost withHost />}
      {phase === "board" && (
        <>
          <TurnLine view={view} big />
          <Board view={view} big />
        </>
      )}
      {phase === "question" && <ClockView view={view} serverNow={serverNow} />}
      {(phase === "question" || phase === "judging" || phase === "reveal") && (
        <QuestionView view={view} big />
      )}
      {phase === "judging" && <p className="font-pixel text-[24px] text-mut">{t("judgingWait")}</p>}
      {phase === "reveal" && <Results view={view} />}
      {phase === "finished" && <FinalRanking view={view} big />}
      {phase !== "lobby" && phase !== "finished" && (
        <div className="mt-auto">
          <Seats view={view} big />
        </div>
      )}
    </main>
  );
}
