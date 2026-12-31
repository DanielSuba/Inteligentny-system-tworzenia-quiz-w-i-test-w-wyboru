import { useTranslation } from "react-i18next";
import { joinLink, qrUrl } from "@/api/games";
import { PixelIcon } from "@/components/ui/PixelIcon";

type LobbyPlayer = { id: string; nickname: string; connected: boolean; isHost: boolean };
type Props = {
  view: { code: string; players: LobbyPlayer[] };
  isHost: boolean;
  withHost?: boolean; // pokazac tez hosta, ktory gra
  noList?: boolean; // host Jeopardy ma wlasna liste graczy z kolejnoscia
  onKick?: (playerId: string) => void;
};

// lobby: kod gry, QR i link (na ekranie hosta), lista graczy
export function Lobby({ view, isHost, withHost, noList, onKick }: Props) {
  const { t } = useTranslation("game");
  const players = view.players.filter((p) => withHost || !p.isHost);
  return (
    <div className="flex flex-col gap-6">
      {isHost ? (
        <div className="flex flex-wrap items-center gap-6">
          <img
            src={qrUrl(view.code)}
            alt={t("lobby.qr")}
            className="size-40 border border-line shadow-ring"
          />
          <div className="flex flex-col gap-1">
            <span className="pixel uppercase text-mut">{t("lobby.code")}</span>
            <span className="font-pixel text-[48px] tracking-widest text-acc">{view.code}</span>
            <span className="text-sm break-all text-mut">{joinLink(view.code)}</span>
          </div>
        </div>
      ) : (
        <p className="font-pixel text-[16px] text-mut">{t("lobby.waiting")}</p>
      )}
      {!noList && (
        <div className="flex flex-col gap-2">
          <span className="pixel uppercase text-mut">
            {t("lobby.players", { n: players.length })}
          </span>
          <ul className="flex flex-wrap gap-2">
            {players.map((p) => (
              <li
                key={p.id}
                className={`flex items-center gap-2 border border-line bg-surf2 px-3 py-1.5 shadow-ring ${p.connected ? "" : "text-mut"}`}
              >
                {p.nickname}
                {isHost && onKick && (
                  <button
                    onClick={() => onKick(p.id)}
                    aria-label={t("host.kick", { name: p.nickname })}
                    className="text-mut hover:text-bad"
                  >
                    <PixelIcon name="close" scale={1} />
                  </button>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
