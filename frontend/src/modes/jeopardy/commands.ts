import type { JeopardyCommand, JeopardyMove, JeopardySettings } from "@/api/jeopardy";

export const DEFAULTS: JeopardySettings = {
  display: "shared_screen",
  stealOrder: "order",
  penaltyPct: 100,
  autoScore: false,
  answerMode: "pass",
  timerOn: true,
  timerS: 60,
  maxPlayers: 16,
  hostPlays: false,
};

export type Ack = { ok: boolean; error?: string };
export type Command = (
  action: JeopardyCommand["action"],
  extra?: Partial<JeopardyCommand>,
) => Promise<void>;
export type Move = (
  action: JeopardyMove["action"],
  key: string,
  extra?: Partial<JeopardyMove>,
) => Promise<void>;

// ruch gracza z pustymi polami (serwer oczekuje kompletnego obiektu)
export const makeMove = (
  action: JeopardyMove["action"],
  questionKey: string,
  extra: Partial<JeopardyMove> = {},
) => ({ optionKeys: [], odp: "", matches: {}, ...extra, action, questionKey }) as JeopardyMove;

export const makeCommand = (
  action: JeopardyCommand["action"],
  extra: Partial<JeopardyCommand> = {},
) => ({ ...extra, action }) as JeopardyCommand;

export const signed = (n: number) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0");
