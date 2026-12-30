import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export const select =
  "border border-line bg-surf2 px-3 py-2 text-fg shadow-ring outline-none focus:border-acc";

// przycisk-przelacznik (wybor strategii, typu, liczby)
export function Chip(props: { on: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={props.on}
      onClick={props.onClick}
      className={cn(
        "border px-3 py-1 text-sm",
        props.on ? "border-acc text-acc" : "border-line text-mut hover:text-fg",
      )}
    >
      {props.children}
    </button>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4 border-t border-line pt-5">
      <h2 className="pixel uppercase text-mut">{title}</h2>
      {children}
    </section>
  );
}

// pasek postepu z 20 kafelkow
export function Progress({ done, total }: { done: number; total: number }) {
  const part = total ? (20 * done) / total : 0;
  return (
    <div className="flex h-2 gap-0.5" aria-hidden>
      {Array.from({ length: 20 }, (_, i) => (
        <i key={i} className={cn("flex-1", i < part ? "bg-acc" : "bg-surf2")} />
      ))}
    </div>
  );
}
