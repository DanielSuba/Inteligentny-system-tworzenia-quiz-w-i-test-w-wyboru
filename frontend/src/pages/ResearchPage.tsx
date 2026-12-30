import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { listExperiments, type Experiment } from "@/api/research";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { errorText } from "@/lib/errors";

// lista eksperymentow
export function ResearchPage() {
  const { t, i18n } = useTranslation("research");
  const navigate = useNavigate();
  const [items, setItems] = useState<Experiment[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    listExperiments()
      .then(setItems)
      .catch((e) => setError(errorText(e)));
  }, []);

  const date = (s: string) =>
    new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium" }).format(new Date(s));

  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center gap-3 border-t border-line pt-5">
        <h1 className="pixel mr-auto uppercase">{t("title")}</h1>
        <Button onClick={() => navigate("/research/new")}>+ {t("new")}</Button>
      </div>
      <p className="text-mut">{t("lead")}</p>
      {error && <Notice kind="error">{error}</Notice>}
      {items?.length === 0 && <p className="py-4">{t("empty")}</p>}
      <ul className="flex flex-col">
        {items?.map((e) => (
          <li key={e.id} className="border-b border-dashed border-line py-3">
            <Link to={`/research/${e.id}`} className="flex flex-wrap items-baseline gap-x-4">
              <span className="min-w-0 flex-1 basis-60 truncate font-bold hover:text-acc">
                {e.name}
              </span>
              <span className="text-sm text-mut">
                {t(`status.${e.status}`)} · {t("jobs", { done: e.jobsDone, total: e.jobs })} ·{" "}
                {t("questions", { n: e.questions })} · {date(e.createdAt)}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
