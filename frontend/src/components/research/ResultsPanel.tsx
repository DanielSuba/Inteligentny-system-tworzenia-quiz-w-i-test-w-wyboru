import { useEffect, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { getResults, type ExperimentDetail, type ResultRow, type Results } from "@/api/research";
import { AgreementTable } from "@/components/research/AgreementTable";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

const criteria = [
  "correctness",
  "sourceFidelity",
  "unambiguous",
  "distractors",
  "language",
  "value",
] as const;

type Num = number | null | undefined;
const pct = (v: Num) => (v == null ? "—" : `${Math.round(v * 100)}%`);
const num = (v: Num, d = 2) => (v == null ? "—" : v.toFixed(d));

// tabele wynikow: sprawdzenia automatyczne, oceny sedziego i czlowieka, zgodnosc ocen
export function ResultsPanel({ exp }: { exp: ExperimentDetail }) {
  const { t } = useTranslation("research");
  const [res, setRes] = useState<Results | null>(null);
  const [error, setError] = useState("");
  // odswiezenie, gdy przybylo zadan albo ocen
  const seen = [exp.jobsDone, exp.rated, exp.rerated, exp.controls];
  const stamp = [...seen, ...exp.judges.map((j) => j.done + j.controlsDone)].join("-");

  useEffect(() => {
    let old = false; // spozniona odpowiedz nie nadpisuje nowszej
    getResults(exp.id)
      .then((r) => !old && setRes(r))
      .catch((e) => !old && setError(errorText(e)));
    return () => {
      old = true;
    };
  }, [exp.id, stamp]);

  if (error) return <Notice kind="error">{error}</Notice>;
  if (!res) return <p className="text-mut">{t("common:loading")}</p>;

  const label = (r: ResultRow) =>
    r.model ? (
      <>
        {r.model} <span className="block text-sm text-mut">{t(`strategy.${r.strategy}`)}</span>
      </>
    ) : (
      t(`mode.${r.label}`)
    );
  const rated = res.byConfig.some((r) => r.judged || r.rated);
  const groups = [res.byConfig, ...(res.byMode.length > 1 ? [res.byMode] : [])];

  return (
    <div className="flex flex-col gap-6">
      {groups.map((rows, i) => (
        <Table
          key={i}
          caption={t(i ? "results.auto_mode" : "results.auto")}
          head={["n", "firstTry", "valid", "grounded", "duplicates", "cost", "time"].map((k) =>
            t(`results.${k}`),
          )}
          rows={rows.map((r) => ({
            label: label(r),
            cells: [
              r.questions,
              pct(r.firstTry),
              pct(r.valid),
              pct(r.grounded),
              pct(r.duplicates),
              r.costUsd == null ? "?" : r.costUsd ? `${r.costUsd.toFixed(3)} $` : "0",
              r.msPerQuestion == null ? "—" : `${(r.msPerQuestion / 1000).toFixed(1)} s`,
            ],
          }))}
        />
      ))}
      {rated &&
        groups.map((rows, i) => (
          <Table
            key={i}
            caption={t(i ? "results.scores_mode" : "results.scores")}
            head={[...criteria.map((c) => t(`criteria.${c}`)), t("results.accept")]}
            rows={rows.map((r) => ({
              label: label(r),
              cells: [
                ...criteria.map((c) => {
                  const show = c === "unambiguous" ? pct : num;
                  return `${show(r.judge[c])} / ${show(r.human[c])}`;
                }),
                pct(r.acceptUnchanged),
              ],
            }))}
          />
        ))}
      {res.judges.map((j) => (
        <div key={j.judge} className="flex flex-col gap-2">
          <p className="font-bold">{t("results.judge", { model: j.judge })}</p>
          <p className="text-sm">
            {j.controls
              ? t("results.detected", { n: j.detected, total: j.controls })
              : t("results.noControls")}
            {Object.entries(j.byType).map(([k, [ok, all]]) => (
              <span key={k} className="text-mut">
                {" "}
                · {t(`controls.${k}`)}: {ok}/{all}
              </span>
            ))}
          </p>
          <AgreementTable title={t("results.withHuman")} rows={j.agreement} />
        </div>
      ))}
      <AgreementTable title={t("results.self")} rows={res.selfAgreement} />
      <p className="text-sm text-mut">{t("results.note")}</p>
    </div>
  );
}

type TableProps = {
  caption: string;
  head: string[];
  rows: { label: ReactNode; cells: (string | number)[] }[];
};

function Table({ caption, head, rows }: TableProps) {
  const { t } = useTranslation("research");
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left">
        <caption className="pb-2 text-left text-sm text-mut">{caption}</caption>
        <thead className="text-sm text-mut">
          <tr>
            <th scope="col" className="py-1 pr-4 font-normal">
              {t("results.config")}
            </th>
            {head.map((h) => (
              <th key={h} scope="col" className="py-1 pr-4 text-right align-bottom font-normal">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-t border-dashed border-line">
              <th scope="row" className="py-2 pr-4 font-normal">
                {r.label}
              </th>
              {r.cells.map((c, k) => (
                <td key={k} className="py-2 pr-4 text-right whitespace-nowrap tabular-nums">
                  {c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
