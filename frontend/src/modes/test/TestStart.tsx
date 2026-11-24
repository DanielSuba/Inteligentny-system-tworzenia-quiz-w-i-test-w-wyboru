import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import type { TestInfo } from "@/api/linktest";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";

type Props = { info: TestInfo; busy: boolean; onStart: (nickname: string) => void };

// start testu: informacja o badaniu, zgoda i nick (bez konta)
export function TestStart({ info, busy, onStart }: Props) {
  const { t } = useTranslation("linktest");
  const [nick, setNick] = useState("");
  const [consent, setConsent] = useState(false);
  const [tried, setTried] = useState(false);
  const nickOk = nick.trim().length >= 2 && nick.trim().length <= 24;

  function submit(e: FormEvent) {
    e.preventDefault();
    setTried(true);
    if (nickOk && consent) onStart(nick.trim());
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-5">
      <header className="flex flex-col gap-1">
        <p className="pixel uppercase text-mut">{t("title")}</p>
        <h1 className="text-2xl font-bold text-balance">{info.title}</h1>
        <p className="font-pixel text-[16px] text-mut">
          {t("questions", { count: info.questionCount })}
        </p>
      </header>

      <div className="flex flex-col gap-2 border-l-2 border-acc pl-3 text-sm">
        <p>{t("about.what")}</p>
        <p>{t("about.rules")}</p>
        <p className="text-mut">{t("about.data")}</p>
      </div>

      <Field
        label={t("nick")}
        value={nick}
        maxLength={24}
        onChange={(e) => setNick(e.target.value)}
        error={tried && !nickOk ? t("nickError") : undefined}
        hint={t("nickHint")}
      />
      <label className="flex items-start gap-3 text-sm">
        <input
          type="checkbox"
          checked={consent}
          onChange={(e) => setConsent(e.target.checked)}
          className="mt-0.5 size-4 shrink-0 accent-[var(--acc)]"
        />
        <span className={tried && !consent ? "text-bad" : ""}>{t("consent")}</span>
      </label>
      <Button type="submit" className="self-start" busy={busy}>
        {t("start")}
      </Button>
    </form>
  );
}
