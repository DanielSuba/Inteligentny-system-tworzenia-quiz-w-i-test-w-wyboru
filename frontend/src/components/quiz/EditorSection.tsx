import { useState, type ReactNode } from "react";

type Props = { id: string; title: string; defaultOpen?: boolean; children: ReactNode };

const key = (id: string) => `apocrypha-section-${id}`;

// stan sekcji z przegladarki (brak localStorage = wartosc domyslna)
function readOpen(id: string, fallback: boolean): boolean {
  try {
    const v = localStorage.getItem(key(id));
    return v === null ? fallback : v === "1";
  } catch {
    return fallback;
  }
}

// zwijana sekcja edytora; zapamietuje, czy byla rozwinieta
export function EditorSection({ id, title, defaultOpen = false, children }: Props) {
  const [open, setOpen] = useState(() => readOpen(id, defaultOpen));

  function toggle(next: boolean) {
    setOpen(next);
    try {
      localStorage.setItem(key(id), next ? "1" : "0");
    } catch {
      // bez localStorage stan trwa do odswiezenia strony
    }
  }

  return (
    <details
      open={open}
      onToggle={(e) => toggle((e.currentTarget as HTMLDetailsElement).open)}
      className="border-t border-line pt-4"
    >
      <summary className="pixel cursor-pointer uppercase text-mut hover:text-fg">{title}</summary>
      <div className="mt-4 flex flex-col gap-3">{children}</div>
    </details>
  );
}
