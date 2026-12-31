import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { AnswerPad } from "@/modes/jeopardy/AnswerPad";
import { Board } from "@/modes/jeopardy/Board";
import { ClockView } from "@/modes/jeopardy/ClockView";
import type { Move } from "@/modes/jeopardy/commands";
import { QuestionView } from "@/modes/jeopardy/QuestionView";
import { FinalRanking, Results } from "@/modes/jeopardy/Results";
import { Seats } from "@/modes/jeopardy/Seats";
import { TurnLine } from "@/modes/jeopardy/TurnLine";
import { Lobby } from "@/modes/kahoot/Lobby";

type Props = { view: JeopardyView; move: Move; serverNow: () => number };

// telefon gracza: plansza do wyboru, pytanie z polem odpowiedzi, wynik
export function PlayerView({ view, move, serverNow }: Props) {
  const { t } = useTranslation("jeopardy");
  const { phase, me } = view;
  const myTurn = !!me && view.turnId === me.id;
  // w trybie "Odpowiadam" pytanie i opcje widac przed zgloszeniem
  const padHasOptions =
    me?.move === "declared" || view.answerMode === "pass" || view.mainId === me?.id;
  return (
    <>
      {phase === "lobby" && <Lobby view={view} isHost={false} withHost />}
      {phase === "board" && (
        <>
          <TurnLine view={view} />
          <Board view={view} onPick={myTurn ? (key) => move("pick", key) : undefined} />
        </>
      )}
      {phase === "question" && (
        <>
          <ClockView view={view} serverNow={serverNow} />
          <QuestionView
            view={view}
            options={!padHasOptions || me?.move === "skipped"}
            mediaHere={view.settings.display === "own_device"}
          />
          <AnswerPad key={view.question?.key} view={view} move={move} />
        </>
      )}
      {phase === "judging" && (
        <>
          <QuestionView view={view} mediaHere={false} />
          <p className="font-pixel text-[16px] text-mut">{t("judgingWait")}</p>
        </>
      )}
      {phase === "reveal" && (
        <>
          <QuestionView view={view} mediaHere={false} />
          <Results view={view} />
        </>
      )}
      {phase === "finished" ? (
        <FinalRanking view={view} />
      ) : (
        phase !== "lobby" && <Seats view={view} />
      )}
    </>
  );
}
