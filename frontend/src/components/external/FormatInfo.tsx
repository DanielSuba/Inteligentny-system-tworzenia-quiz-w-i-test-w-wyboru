import { useState } from "react";
import { useTranslation } from "react-i18next";
import { getFormat } from "@/api/external";
import type { S } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";
import { downloadText } from "@/lib/files";

const JSON_TYPE = "application/json";

// opis formatu pliku; przyklad i schemat pobierane z backendu dopiero po rozwinieciu
export function FormatInfo() {
  const { t } = useTranslation("external");
  const [format, setFormat] = useState<S["FormatOut"] | null>(null);
  const [error, setError] = useState("");

  function load(open: boolean) {
    if (!open || format) return;
    getFormat()
      .then(setFormat)
      .catch((e) => setError(errorText(e)));
  }

  return (
    <details className="border-t border-line pt-5" onToggle={(e) => load(e.currentTarget.open)}>
      <summary className="pixel cursor-pointer uppercase text-mut hover:text-fg">
        {t("format")}
      </summary>
      <div className="mt-4 flex flex-col gap-3">
        <p className="text-sm text-mut">{t("formatText")}</p>
        {error && <Notice kind="error">{error}</Notice>}
        {format && (
          <>
            <pre className="max-h-96 overflow-auto border border-line bg-surf2 p-3 text-sm">
              {format.example}
            </pre>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                onClick={() => downloadText("przyklad.json", format.example, JSON_TYPE)}
              >
                {t("example")}
              </Button>
              <Button
                variant="secondary"
                onClick={() =>
                  downloadText(
                    "schemat.json",
                    JSON.stringify(format.jsonSchema, null, 2),
                    JSON_TYPE,
                  )
                }
              >
                {t("schema")}
              </Button>
            </div>
          </>
        )}
      </div>
    </details>
  );
}
