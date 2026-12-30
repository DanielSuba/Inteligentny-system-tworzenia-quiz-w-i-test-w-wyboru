import { useTranslation } from "react-i18next";
import type { ExperimentDetail } from "@/api/research";
import { cn } from "@/lib/utils";

// zrodla i lista zadan (zwinieta: bywa ich kilkaset)
export function RunsTable({ exp }: { exp: ExperimentDetail }) {
  const { t } = useTranslation("research");
  return (
    <>
      <ul className="flex flex-col gap-1">
        {exp.sources.map((s) => (
          <li key={s.key} className="flex flex-wrap items-baseline gap-x-3">
            <span className="font-pixel text-acc">{s.key}</span>
            <span className="min-w-0 truncate">{s.name}</span>
            <span className="text-sm text-mut">
              {s.kind === "material" ? t("runs.chunks", { n: s.chunks }) : t("runs.topic")} ·{" "}
              {s.language.toUpperCase()}
            </span>
          </li>
        ))}
      </ul>
      <p className="text-sm text-mut">{t("runs.same")}</p>
      <details>
        <summary className="cursor-pointer text-sm text-mut hover:text-fg">
          {t("runs.show", { n: exp.runs.length })}
        </summary>
        <div className="mt-2 max-h-96 overflow-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-mut">
              <tr>
                {["model", "strategy", "source", "repetition", "state", "made"].map((k) => (
                  <th key={k} scope="col" className="py-1 pr-4 font-normal">
                    {t(`runs.${k}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {exp.runs.map((r) => (
                <tr key={r.position} className="border-t border-dashed border-line align-top">
                  <td className="py-1 pr-4">{r.model}</td>
                  <td className="py-1 pr-4">{t(`strategy.${r.strategy}`)}</td>
                  <td className="py-1 pr-4">{r.sourceKey}</td>
                  <td className="py-1 pr-4">{r.repetition}</td>
                  <td className={cn("py-1 pr-4", r.status === "error" && "text-bad")}>
                    {r.status === "running" ? `${r.progress}%` : t(`runs.status_${r.status}`)}
                    {r.error && (
                      <span className="block max-w-80 truncate text-bad" title={r.error}>
                        {r.error}
                      </span>
                    )}
                  </td>
                  <td className="py-1">{r.questions}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}
