import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { GenMedia } from "@/api/generation";
import { MediaView } from "@/components/quiz/MediaView";
import { Button } from "@/components/ui/Button";
import { fmtTime } from "@/lib/media";

// link do mediow podany przez czat: podglad, a gdy nie dziala, powod i adres do sprawdzenia
export function ParsedMedia({ media, broken }: { media: GenMedia; broken?: boolean }) {
  const { t } = useTranslation(["external", "quiz"]);
  const [open, setOpen] = useState(false);
  const item = media.item;

  if (!item || broken)
    return (
      <div className="flex flex-col gap-1 border border-bad p-3 text-sm">
        <p className="font-bold text-bad">
          {t(`quiz:media.${media.kind}`)}: {t(`mediaErrors.${media.error ?? "noImage"}`)}
        </p>
        <p className="break-all text-mut">{media.url}</p>
        <p>{t("mediaFix")}</p>
      </div>
    );

  const part =
    item.startS != null || item.endS != null
      ? ` · ${fmtTime(item.startS ?? 0)}–${item.endS != null ? fmtTime(item.endS) : ""}`
      : "";
  return (
    <div className="flex flex-col gap-2">
      <p className="text-sm break-words text-mut">
        {t(`quiz:media.${media.kind}`)}
        {media.title && `: ${media.title}`}
        {part} ·{" "}
        <a
          href={media.url}
          target="_blank"
          rel="noreferrer noopener"
          className="text-acc hover:underline"
        >
          {t("mediaOpen")}
        </a>
      </p>
      {media.unverified && item.kind !== "image" && (
        <p className="text-sm text-bad">{t("mediaUnverified")}</p>
      )}
      {/* odtwarzacze dopiero po kliknieciu: przy wielu pytaniach strona bylaby ciezka */}
      {item.kind === "image" || open ? (
        <MediaView media={item} />
      ) : (
        <Button variant="secondary" className="self-start" onClick={() => setOpen(true)}>
          {t("mediaShow")}
        </Button>
      )}
    </div>
  );
}
