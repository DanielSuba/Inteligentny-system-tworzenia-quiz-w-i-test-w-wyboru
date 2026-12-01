import { useState, type DragEvent } from "react";
import { useTranslation } from "react-i18next";
import { answerColor } from "@/components/quiz/answerLook";
import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/utils";

export type Placed = Record<string, number>; // element -> numer wiadra

type Item = { id: string; text: string | null };

type Props = {
  items: Item[];
  buckets: string[];
  busy?: boolean;
  // po odpowiedzi: poprawne przypisania (pulapek brak); wtedy pole jest tylko do odczytu
  correct?: Record<string, number> | null;
  sendLabel?: string;
  onSend: (placed: Placed) => void;
};

// dopasowanie: stuknij element, potem wiadro (na komputerze mozna tez przeciagac)
export function MatchAnswer({ items, buckets, busy, correct, sendLabel, onSend }: Props) {
  const { t } = useTranslation("quiz");
  const [placed, setPlaced] = useState<Placed>({});
  const [held, setHeld] = useState<string | null>(null);
  const done = correct != null;

  // wrzuca element do wiadra (albo z powrotem na bok przy bucket = null)
  function put(id: string, bucket: number | null) {
    setPlaced((p) => {
      const next = { ...p };
      if (bucket === null) delete next[id];
      else next[id] = bucket;
      return next;
    });
    setHeld(null);
  }

  function tapItem(id: string) {
    if (done) return;
    setHeld((h) => (h === id ? null : id));
  }

  function tapBucket(bucket: number | null) {
    if (!done && held) put(held, bucket);
  }

  const onDrop = (bucket: number | null) => (e: DragEvent) => {
    e.preventDefault();
    const id = e.dataTransfer.getData("text/plain");
    if (id && !done) put(id, bucket);
  };

  // stan elementu po sprawdzeniu: dobrze / zle (i gdzie powinien byc)
  function verdict(id: string) {
    if (!done) return null;
    const want = correct?.[id];
    return placed[id] === want ? "ok" : "bad";
  }

  function chip(it: Item) {
    const v = verdict(it.id);
    const want = correct?.[it.id];
    return (
      <button
        key={it.id}
        type="button"
        draggable={!done}
        onDragStart={(e) => e.dataTransfer.setData("text/plain", it.id)}
        onClick={() => tapItem(it.id)}
        aria-pressed={held === it.id}
        className={cn(
          "border bg-surf2 px-3 py-2 text-left shadow-ring",
          held === it.id ? "border-acc text-acc" : "border-line",
          v === "ok" && "border-ok text-ok",
          v === "bad" && "border-bad text-bad",
        )}
      >
        {it.text}
        {v === "bad" && (
          <span className="block text-xs text-mut">
            {want === undefined ? t("match.shouldStay") : t("match.shouldBe", { b: buckets[want] })}
          </span>
        )}
      </button>
    );
  }

  const loose = items.filter((it) => placed[it.id] === undefined);
  return (
    <div className="flex flex-col gap-4">
      {!done && <p className="text-sm text-mut">{t("match.hint")}</p>}
      <div
        role="group"
        aria-label={t("match.aside")}
        onClick={() => tapBucket(null)}
        onDragOver={(e) => e.preventDefault()}
        onDrop={onDrop(null)}
        className="flex min-h-12 flex-wrap gap-2 border border-dashed border-line p-2"
      >
        {loose.length ? (
          loose.map((it) => (
            <span key={it.id} onClick={(e) => e.stopPropagation()}>
              {chip(it)}
            </span>
          ))
        ) : (
          <span className="self-center text-sm text-mut">{t("match.asideEmpty")}</span>
        )}
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {buckets.map((b, i) => (
          <div
            key={i}
            role="group"
            aria-label={b}
            onClick={() => tapBucket(i)}
            onDragOver={(e) => e.preventDefault()}
            onDrop={onDrop(i)}
            className={cn(
              "flex min-h-24 cursor-pointer flex-col gap-2 border-2 p-2 shadow-ring",
              held ? "border-acc" : "border-line",
            )}
          >
            <span className="font-bold" style={{ color: answerColor(i) }}>
              {b}
            </span>
            <div className="flex flex-wrap gap-2">
              {items
                .filter((it) => placed[it.id] === i)
                .map((it) => (
                  <span key={it.id} onClick={(e) => e.stopPropagation()}>
                    {chip(it)}
                  </span>
                ))}
            </div>
          </div>
        ))}
      </div>
      {!done && (
        <Button
          className="self-start"
          busy={busy}
          disabled={!Object.keys(placed).length}
          onClick={() => onSend(placed)}
        >
          {sendLabel ?? t("preview.check")}
        </Button>
      )}
    </div>
  );
}
