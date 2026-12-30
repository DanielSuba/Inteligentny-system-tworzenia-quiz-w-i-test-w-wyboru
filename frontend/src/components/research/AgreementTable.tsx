import { useTranslation } from "react-i18next";
import type { Agreement } from "@/api/research";

// zgodnosc dwoch ocen (kappa) dla kazdego kryterium; nic nie pokazuje, gdy nie ma par
export function AgreementTable({ title, rows }: { title: string; rows: Agreement[] }) {
  const { t } = useTranslation("research");
  if (!rows.some((r) => r.n)) return null;
  return (
    <div className="flex flex-col gap-1">
      <p className="text-sm text-mut">{title}</p>
      <dl className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
        {rows.map((r) => (
          <div key={r.criterion} className="flex gap-1.5">
            <dt className="text-mut">{t(`criteria.${r.criterion}`)}:</dt>
            <dd className="tabular-nums">
              {r.kappa == null ? "—" : r.kappa.toFixed(2)}{" "}
              <span className="text-mut">(n={r.n})</span>
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
