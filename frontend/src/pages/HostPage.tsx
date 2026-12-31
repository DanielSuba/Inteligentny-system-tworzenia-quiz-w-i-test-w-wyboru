import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { Notice } from "@/components/ui/Notice";
import { makeCommand, makeMove, type Ack } from "@/modes/jeopardy/commands";
import { HostView } from "@/modes/jeopardy/HostView";
import { cmd } from "@/modes/kahoot/commands";
import { HostPanel } from "@/modes/kahoot/HostPanel";
import { HostPlayers } from "@/modes/kahoot/HostPlayers";
import { Leaderboard } from "@/modes/kahoot/Leaderboard";
import { Lobby } from "@/modes/kahoot/Lobby";
import { Pilot } from "@/modes/kahoot/Pilot";
import { Stage } from "@/modes/kahoot/Stage";
import { useGame } from "@/modes/kahoot/useGame";

// ekran hosta: wspolny ekran (pytanie, licznik, wyniki) + panel sterowania; gdy host gra, takze pilot
export function HostPage() {
  const { code = "" } = useParams();
  const { t } = useTranslation("game");
  const { view, error, connected, answer, command, serverNow } = useGame({ code, host: true });
  const [ackError, setAckError] = useState("");

  if (error) return <Notice kind="error">{t(`errors.${error}`, { defaultValue: error })}</Notice>;
  if (!view) return <p className="pixel text-mut">{t("common:loading")}</p>;

  if (view.mode === "jeopardy") {
    const show = (res: Ack) =>
      setAckError(
        res.ok ? "" : t([`errors.${res.error}`, `jeopardy:errors.${res.error}`, "errors.unknown"]),
      );
    return (
      <div className="flex flex-col gap-5">
        <header className="flex flex-wrap items-baseline gap-x-4 border-b border-line pb-3">
          <h1 className="mr-auto min-w-0 truncate text-xl font-bold">{view.title}</h1>
          <span className="font-pixel text-[16px] text-mut">
            {t("lobby.code")} {view.code}
          </span>
        </header>
        {!connected && <Notice kind="info">{t("play.reconnecting")}</Notice>}
        {ackError && <Notice kind="error">{ackError}</Notice>}
        <HostView
          view={view}
          command={async (action, extra) => show(await command(makeCommand(action, extra)))}
          move={async (action, key, extra) => show(await answer(makeMove(action, key, extra)))}
          serverNow={serverNow}
        />
      </div>
    );
  }

  const me = view.me; // host, ktory gra
  return (
    <div className="mx-auto grid max-w-6xl gap-6 lg:grid-cols-[1fr_18rem]">
      <section className="flex min-w-0 flex-col gap-6">
        <header className="flex flex-wrap items-baseline gap-x-4 border-b border-line pb-3">
          <h1 className="mr-auto truncate text-xl font-bold">{view.title}</h1>
          <span className="font-pixel text-[16px] text-mut">
            {t("lobby.code")} {view.code}
          </span>
        </header>
        {!connected && <Notice kind="info">{t("play.reconnecting")}</Notice>}
        {view.phase === "lobby" && (
          <Lobby view={view} isHost onKick={(id) => command(cmd("kick", { playerId: id }))} />
        )}
        {(view.phase === "question" || view.phase === "grading" || view.phase === "reveal") && (
          <Stage view={view} serverNow={serverNow} />
        )}
        {view.phase === "question" && me && view.question && !view.paused && (
          <div className="flex flex-col gap-2 border-t border-line pt-4">
            <span className="pixel uppercase text-mut">{t("host.yourAnswer")}</span>
            <Pilot
              key={view.question.key}
              q={{
                ...view.question,
                options: view.question.options.map((o) => ({ ...o, text: null })),
              }}
              answered={me.answered}
              onAnswer={answer}
            />
          </div>
        )}
        {view.phase === "leaderboard" && <Leaderboard view={view} />}
        {view.phase === "finished" && <Leaderboard view={view} final />}
      </section>
      <aside className="flex flex-col gap-5">
        <HostPanel view={view} command={command} />
        {view.phase !== "lobby" && <HostPlayers view={view} command={command} />}
      </aside>
    </div>
  );
}
