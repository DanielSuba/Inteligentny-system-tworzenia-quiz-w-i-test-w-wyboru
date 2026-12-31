import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { Button } from "@/components/ui/Button";
import { AnswerPad } from "@/modes/jeopardy/AnswerPad";
import { Board } from "@/modes/jeopardy/Board";
import { ClockView } from "@/modes/jeopardy/ClockView";
import type { Command, Move } from "@/modes/jeopardy/commands";
import { HostActions, HostExtras } from "@/modes/jeopardy/HostActions";
import { HostSeats } from "@/modes/jeopardy/HostSeats";
import { JudgePanel } from "@/modes/jeopardy/JudgePanel";
import { QuestionView } from "@/modes/jeopardy/QuestionView";
import { FinalRanking, Results } from "@/modes/jeopardy/Results";
import { SettingsForm } from "@/modes/jeopardy/SettingsForm";
import { TurnLine } from "@/modes/jeopardy/TurnLine";
import { Lobby } from "@/modes/kahoot/Lobby";

type Props = {
  view: JeopardyView;
  command: Command;
  move: Move;
  serverNow: () => number;
};

// panel wladcy pokoju: ta sama gra co u graczy + sterowanie, ocena, punkty i zasady
export function HostView({ view, command, move, serverNow }: Props) {
  const { t } = useTranslation("jeopardy");
  const { phase, me } = view;
  const plays = !!me;
  const shared = view.settings.display === "shared_screen";
  const screenLink = shared && (
    <p className="text-sm text-mut">
      <a
        href={`/screen/${view.code}`}
        target="_blank"
        rel="noreferrer"
        className="text-acc underline"
      >
        {t("host.openScreen")}
      </a>{" "}
      {t("host.openScreenHint", { url: `${window.location.host}/screen/${view.code}` })}
    </p>
  );
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <section className="flex min-w-0 flex-col gap-5">
        {phase === "lobby" && <Lobby view={view} isHost noList />}
        {phase === "lobby" && screenLink}
        {phase === "board" && (
          <>
            <TurnLine view={view} />
            <Board view={view} onPick={(key) => command("pick", { questionKey: key })} />
            {view.turnId !== me?.id && <p className="text-sm text-mut">{t("host.pickHint")}</p>}
          </>
        )}
        {phase === "question" && (
          <>
            <ClockView view={view} serverNow={serverNow} />
            <QuestionView
              view={view}
              options={
                !plays ||
                (me.move !== "declared" && view.mainId !== me.id && view.answerMode === "optIn")
              }
              mediaHere={!shared}
            />
            {plays && <AnswerPad key={view.question?.key} view={view} move={move} />}
          </>
        )}
        {phase === "judging" && (
          <>
            <QuestionView view={view} mediaHere={false} />
            <JudgePanel view={view} command={command} />
          </>
        )}
        {phase === "reveal" && (
          <>
            <QuestionView view={view} mediaHere={false} />
            <Results view={view} />
          </>
        )}
        {phase === "finished" && <FinalRanking view={view} />}
        <HostExtras view={view} command={command} />
        <HostActions view={view} command={command} />
      </section>
      <aside className="flex min-w-0 flex-col gap-6">
        <HostSeats view={view} command={command} />
        {phase !== "finished" && (
          <>
            <details className="border-t border-line pt-3">
              <summary className="min-h-11 cursor-pointer py-2">{t("host.rules")}</summary>
              <p className="pb-4 text-sm text-mut">{t("host.rulesHint")}</p>
              <SettingsForm
                inGame
                value={view.settings}
                onChange={(settings) => command("settings", { settings })}
              />
            </details>
            {phase !== "lobby" && screenLink}
            <Button
              variant="ghost"
              className="self-start"
              onClick={() => window.confirm(t("host.endConfirm")) && command("end")}
            >
              {t("host.end")}
            </Button>
          </>
        )}
      </aside>
    </div>
  );
}
