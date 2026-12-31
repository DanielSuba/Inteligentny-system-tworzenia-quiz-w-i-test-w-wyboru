import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { FileError } from "@/api/external";
import { Button } from "@/components/ui/Button";
import { copyText } from "@/lib/files";

// bledy w pliku z numerem pytania i polem; mozna je skopiowac i odeslac do czatu
export function FileErrors({ errors }: { errors: FileError[] }) {
  const { t } = useTranslation("external");
  const [copied, setCopied] = useState<boolean | null>(null);

  const lines = errors.map((e) => {
    const code = e.code === "json" && e.info ? "jsonLine" : e.code;
    const where = [e.question != null && t("where", { n: e.question }), e.field]
      .filter(Boolean)
      .join(", ");
    return (where ? `${where}: ` : "") + t(`errors.${code}`, { info: e.info });
  });

  return (
    <div role="alert" className="flex flex-col gap-3 border border-bad p-3">
      <p className="font-bold text-bad">{t("errorsTitle")}</p>
      <ul className="flex max-h-60 list-disc flex-col gap-1 overflow-auto pl-5 text-sm">
        {lines.map((line, i) => (
          <li key={i} className="break-words">
            {line}
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant="secondary"
          onClick={async () => setCopied(await copyText([t("fixPrompt"), ...lines].join("\n- ")))}
        >
          {t("copyErrors")}
        </Button>
        {copied !== null && (
          <span role="status" className="text-sm text-mut">
            {t(copied ? "copied" : "copyFailed")}
          </span>
        )}
      </div>
    </div>
  );
}
