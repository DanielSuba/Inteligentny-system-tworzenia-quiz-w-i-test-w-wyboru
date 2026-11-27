import { useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";
import { getGameInfo, joinGame, savePlayer, savedPlayer } from "@/api/games";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Notice } from "@/components/ui/Notice";
import { useAuth } from "@/hooks/useAuth";
import { errorText } from "@/lib/errors";

// dolaczanie do gry: kod (z linku albo wpisany) i nick; zalogowany gra pod nazwa z profilu
export function JoinPage() {
  const params = useParams();
  const { t } = useTranslation("game");
  const { user } = useAuth();
  const navigate = useNavigate();
  const [code, setCode] = useState(params.code ?? "");
  const [nick, setNick] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // ta przegladarka juz jest w tej grze: od razu do gry
  useEffect(() => {
    if (params.code && savedPlayer(params.code))
      navigate(`/game/${params.code}`, { replace: true });
  }, [params.code, navigate]);

  async function join(e: FormEvent) {
    e.preventDefault();
    const c = code.replace(/\D/g, "");
    if (c.length !== 6) return setError(t("join.badCode"));
    setBusy(true);
    setError("");
    try {
      await getGameInfo(c);
      const res = await joinGame(c, user ? "" : nick.trim());
      savePlayer(c, res.playerToken);
      navigate(`/game/${c}`);
    } catch (err) {
      setError(errorText(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={join} className="mx-auto flex max-w-md flex-col gap-5">
      <h1 className="pixel uppercase">{t("join.title")}</h1>
      <Field
        label={t("join.code")}
        value={code}
        inputMode="numeric"
        maxLength={7}
        onChange={(e) => setCode(e.target.value)}
        autoFocus={!params.code}
      />
      {user ? (
        <p className="text-sm text-mut">{t("join.asUser", { name: user.displayName })}</p>
      ) : (
        <Field
          label={t("join.nick")}
          value={nick}
          maxLength={24}
          onChange={(e) => setNick(e.target.value)}
          hint={t("join.nickHint")}
          autoFocus={!!params.code}
        />
      )}
      {error && <Notice kind="error">{error}</Notice>}
      <Button type="submit" className="self-start" busy={busy}>
        {t("join.go")}
      </Button>
    </form>
  );
}
