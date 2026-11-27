import type { HostEvent } from "@/api/games";

// polecenie hosta z pustymi polami (serwer oczekuje kompletnego obiektu)
export const cmd = (action: HostEvent["action"], extra: Partial<HostEvent> = {}) =>
  ({ action, seconds: null, playerId: null, delta: null, correct: null, ...extra }) as HostEvent;
