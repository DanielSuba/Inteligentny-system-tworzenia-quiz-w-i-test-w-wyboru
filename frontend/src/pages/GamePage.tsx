import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { savePlayer, savedPlayer, type AnswerEvent } from "@/api/games";
import { Notice } from "@/components/ui/Notice";
import { makeMove, type Move } from "@/modes/jeopardy/commands";
import { PlayerView } from "@/modes/jeopardy/PlayerView";
import { Leaderboard } from "@/modes/kahoot/Leaderboard";
import { Lobby } from "@/modes/kahoot/Lobby";
import { Pilot } from "@/modes/kahoot/Pilot";
import { Stage } from "@/modes/kahoot/Stage";
import { useGame } from "@/modes/kahoot/useGame";

// widok gracza: lobby, pilot (wspolny ekran) albo pelne pytanie (wlasne urzadzenie), wynik, ranking
export function GamePage() {
  const { code = "" } = useParams();
  const { t } = useTranslation("game");
  const [token] = useState(() => savedPlayer(code));
  const { view, error, connected, kicked, answer, serverNow } = useGame(
    token ? { code, token } : null,
  );
  const [ackError, setAckError] = useState("");

  async function send(a: AnswerEvent) {
    const res = await answer(a);
    setAckError(
      res.ok ? "" : t([`errors.${res.error}`, `jeopardy:errors.${res.error}`, "errors.unknown"]),
    );
  }
  const move: Move = (action, key, extra) => send(makeMove(action, key, extra));

  if (!token || error === "player_not_found") {
    if (token) savePlayer(code, null);
    return (
      <Notice kind="info">
        {t("play.notJoined")}{" "}
        <Link to={`/join/${code}`} className="text-acc underline">
          {t("join.title")}
        </Link>
      </Notice>
    );
  }
  if (kicked) return <Notice kind="error">{t("play.kicked")}</Notice>;
  if (error === "game_not_found") return <Notice kind="error">{t("errors.game_not_found")}</Notice>;
  if (!view) return <p className="pixel text-mut">{t("common:loading")}</p>;

  if (view.mode === "jeopardy") {
    const seat = view.players.find((p) => p.id === view.me?.id);
    return (
      <div className="mx-auto flex max-w-3xl flex-col gap-5">
        <header className="flex items-baseline justify-between gap-3 border-b border-line pb-3">
          <span className="truncate font-bold">{seat?.nickname}</span>
          <span className="font-pixel text-[16px] text-acc">{seat?.score ?? 0}</span>
        </header>
        {!connected && <Notice kind="info">{t("play.reconnecting")}</Notice>}
        {ackError && <Notice kind="error">{ackError}</Notice>}
        <PlayerView view={view} move={move} serverNow={serverNow} />
      </div>
    );
  }

  const me = view.me;
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-5">
      <header className="flex items-baseline justify-between gap-3 border-b border-line pb-3">
        <span className="truncate font-bold">{me?.nickname}</span>
        <span className="font-pixel text-[16px] text-acc">{me?.score ?? 0}</span>
      </header>
      {!connected && <Notice kind="info">{t("play.reconnecting")}</Notice>}
      {ackError && <Notice kind="error">{ackError}</Notice>}

      {view.phase === "lobby" && <Lobby view={view} isHost={false} />}
      {view.phase === "question" && view.question && (
        <>
          {view.display === "own_device" ? (
            <Stage view={view} serverNow={serverNow} showOptions={false} />
          ) : (
            <p className="font-pixel text-[16px] text-mut">
              {t("play.question", { n: view.index + 1, total: view.total })} ·{" "}
              {t("play.lookAtScreen")}
            </p>
          )}
          {view.paused ? (
            <p className="pixel uppercase text-acc">{t("play.paused")}</p>
          ) : (
            <Pilot
              key={view.question.key}
              q={view.question}
              answered={!!me?.answered}
              onAnswer={send}
            />
          )}
        </>
      )}
      {view.phase === "grading" && (
        <p className="font-pixel text-[16px] text-mut">{t("play.grading")}</p>
      )}
      {view.phase === "reveal" && me && me.lastCorrect === null && (
        <p className="font-pixel text-[24px] text-mut">{t("play.skipped")}</p>
      )}
      {view.phase === "reveal" && me && me.lastCorrect !== null && (
        <div className="flex flex-col gap-4">
          <p
            className={`font-pixel text-[32px] ${me.lastCorrect ? "text-ok" : me.lastPoints ? "text-acc" : "text-bad"}`}
          >
            {me.lastCorrect
              ? t("play.good", { points: me.lastPoints })
              : me.lastPoints // dopasowanie: czesc punktow bez zaliczenia
                ? t("play.partial", { points: me.lastPoints })
                : t("play.bad")}
          </p>
          {me.streak > 1 && (
            <p className="text-sm text-mut">{t("play.streak", { n: me.streak })}</p>
          )}
          {view.display === "own_device" && <Stage view={view} serverNow={serverNow} />}
          <p className="text-mut">{t("play.rank", { rank: me.rank })}</p>
        </div>
      )}
      {view.phase === "leaderboard" && <Leaderboard view={view} />}
      {view.phase === "finished" && (
        <>
          {me && (
            <p className="font-pixel text-[24px] text-acc">
              {t("play.finalRank", { rank: me.rank, score: me.score })}
            </p>
          )}
          <Leaderboard view={view} final />
        </>
      )}
    </div>
  );
}
