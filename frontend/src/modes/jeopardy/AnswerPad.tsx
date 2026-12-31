import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { JeopardyView } from "@/api/jeopardy";
import { Button } from "@/components/ui/Button";
import type { Move } from "@/modes/jeopardy/commands";
import { ownAnswer } from "@/modes/jeopardy/ownAnswer";
import { Pilot } from "@/modes/kahoot/Pilot";

type Props = { view: JeopardyView; move: Move };

// pole gracza: odpowiedz, rezygnacja albo zgloszenie; do zamkniecia mozna zmienic zdanie
export function AnswerPad({ view, move }: Props) {
  const { t } = useTranslation("jeopardy");
  const [editing, setEditing] = useState(false);
  const { me, question: q } = view;
  if (!me || !q) return null;
  const isMain = view.mainId === me.id;
  const optIn = view.answerMode === "optIn" && !isMain;

  if (me.move === "skipped") return <p className="text-mut">{t("youSkipped")}</p>;

  if (!editing && (me.move === "answered" || me.move === "passed"))
    return (
      <div className="flex flex-col gap-3" role="status">
        {me.move === "answered" ? (
          <p className="text-lg break-words">
            {t("yourAnswer")} <span className="font-bold text-acc">{ownAnswer(q, me.answer)}</span>
          </p>
        ) : (
          <p className="text-lg text-mut">{t("youPassed")}</p>
        )}
        <Button
          variant="secondary"
          className="min-h-12 self-start"
          onClick={() => (me.move === "passed" && optIn ? move("optIn", q.key) : setEditing(true))}
        >
          {t(me.move === "answered" ? "change" : "answerAnyway")}
        </Button>
      </div>
    );

  if (optIn && me.move === "none")
    return (
      <Button className="min-h-14 w-full text-lg sm:w-auto" onClick={() => move("optIn", q.key)}>
        {t("iAnswer")}
      </Button>
    );

  const send = (action: "answer" | "pass", extra = {}) => {
    setEditing(false);
    void move(action, q.key, extra);
  };
  return (
    <div className="flex flex-col gap-4">
      <Pilot
        q={q}
        answered={false}
        textList
        onAnswer={({ optionKeys, odp, matches }) =>
          send("answer", { optionKeys, odp, matches: matches ?? {} })
        }
      />
      <Button variant="secondary" className="min-h-12 sm:self-start" onClick={() => send("pass")}>
        {t(optIn ? "withdraw" : "pass")}
      </Button>
    </div>
  );
}
