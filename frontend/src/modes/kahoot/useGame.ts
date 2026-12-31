import { useCallback, useEffect, useRef, useState } from "react";
import { io, type Socket } from "socket.io-client";
import type { AnswerEvent, GameView, HostEvent } from "@/api/games";
import type { JeopardyCommand, JeopardyMove, JeopardyView } from "@/api/jeopardy";

type Auth = { code: string; token?: string; host?: boolean; screen?: boolean };
// widok zalezy od trybu gry: rozroznia go pole mode
type View = GameView | JeopardyView;
type Ack = { ok: boolean; error?: string };

// przesuniecie zegara: kilka pomiarow, wybierany ten z najkrotszym czasem w obie strony
async function measureOffset(socket: Socket): Promise<number> {
  let best = { rtt: Infinity, offset: 0 };
  for (let i = 0; i < 3; i++) {
    const t0 = Date.now();
    const res: { serverNow: number } = await socket.emitWithAck("time");
    const t1 = Date.now();
    if (t1 - t0 < best.rtt) best = { rtt: t1 - t0, offset: res.serverNow - (t0 + t1) / 2 };
  }
  return best.offset;
}

// polaczenie z gra: widok od serwera, przesuniecie zegara, wysylanie odpowiedzi i polecen hosta
export function useGame(auth: Auth | null) {
  const [view, setView] = useState<View | null>(null);
  const [error, setError] = useState("");
  const [connected, setConnected] = useState(false);
  const [kicked, setKicked] = useState(false);
  const offset = useRef(0);
  const socket = useRef<Socket | null>(null);
  const code = auth?.code;
  const token = auth?.token;
  const host = auth?.host;
  const screen = auth?.screen;

  useEffect(() => {
    if (!code) return;
    const s = io({
      path: "/ws/socket.io",
      auth: { code, token, host, screen },
      transports: ["websocket"],
      withCredentials: true,
    });
    socket.current = s;
    s.on("connect", () => {
      setConnected(true);
      setError("");
      measureOffset(s)
        .then((o) => (offset.current = o))
        .catch(() => null);
    });
    s.on("disconnect", () => setConnected(false));
    s.on("connect_error", (e) => setError(e.message));
    s.on("state", (v: View) => setView(v));
    s.on("kicked", () => setKicked(true));
    return () => {
      s.disconnect();
      socket.current = null;
    };
  }, [code, token, host, screen]);

  const answer = useCallback(async (a: AnswerEvent | JeopardyMove): Promise<Ack> => {
    if (!socket.current) return { ok: false, error: "not_connected" };
    return socket.current.emitWithAck("answer", a);
  }, []);

  const command = useCallback(async (h: HostEvent | JeopardyCommand): Promise<Ack> => {
    if (!socket.current) return { ok: false, error: "not_connected" };
    return socket.current.emitWithAck("host", h);
  }, []);

  // czas serwera teraz (z poprawka zegara)
  const serverNow = useCallback(() => Date.now() + offset.current, []);

  return { view, error, connected, kicked, answer, command, serverNow };
}
