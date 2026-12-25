import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import { BrandMark } from "../shell/BrandMark";
import type { View } from "../shell/views";

/** System pages (brief 8.11): 404, 500/error and maintenance. All three
 * fail closed — plain words, nothing guessed or filled in — and offer
 * search and home as real next steps. The error page shows the request
 * ID when one is available, so a failure can be traced in the logs. */

function SystemActions({
  onNavigate,
  onRetry,
}: {
  onNavigate: (view: View) => void;
  onRetry?: () => void;
}) {
  const { t } = useTranslation();
  return (
    <div className="row system-actions">
      {onRetry ? (
        <button type="button" className="btn-accent" onClick={onRetry}>
          {t("system.retry")}
        </button>
      ) : null}
      <button type="button" className="btn-ghost" onClick={() => onNavigate("search")}>
        <Icon name="search" /> {t("notFound.search")}
      </button>
      <button type="button" className="btn-ghost" onClick={() => onNavigate("landing")}>
        <Icon name="home" /> {t("notFound.home")}
      </button>
    </div>
  );
}

export function NotFoundPage({ onNavigate }: { onNavigate: (view: View) => void }) {
  const { t } = useTranslation();
  return (
    <section className="screen not-found panel" aria-label={t("notFound.title")}>
      <BrandMark size={40} />
      <p className="not-found-code" aria-hidden="true">
        {t("notFound.code")}
      </p>
      <h1 className="screen-heading">{t("notFound.title")}</h1>
      <p className="muted">{t("notFound.body")}</p>
      <SystemActions onNavigate={onNavigate} />
    </section>
  );
}

export function ErrorPage({
  onNavigate,
  onRetry,
  requestId,
}: {
  onNavigate: (view: View) => void;
  onRetry?: () => void;
  requestId?: string | null;
}) {
  const { t } = useTranslation();
  return (
    <section className="screen not-found panel" aria-label={t("system.errorTitle")}>
      <BrandMark size={40} />
      <p className="not-found-code" aria-hidden="true">
        {t("system.errorCode")}
      </p>
      <h1 className="screen-heading">{t("system.errorTitle")}</h1>
      <p className="muted">{t("system.errorBody")}</p>
      {requestId && requestId !== "-" ? (
        <p className="mono small">{t("system.requestId", { id: requestId })}</p>
      ) : null}
      <SystemActions onNavigate={onNavigate} onRetry={onRetry} />
    </section>
  );
}

export function MaintenancePage({ onNavigate }: { onNavigate: (view: View) => void }) {
  const { t } = useTranslation();
  return (
    <section className="screen not-found panel" aria-label={t("system.maintenanceTitle")}>
      <BrandMark size={40} />
      <h1 className="screen-heading">{t("system.maintenanceTitle")}</h1>
      <p className="muted">{t("system.maintenanceBody")}</p>
      <SystemActions onNavigate={onNavigate} />
    </section>
  );
}
