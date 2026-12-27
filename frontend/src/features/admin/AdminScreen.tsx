import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, adminDisableUser, adminListUsers, type UserProfile } from "../../api/client";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";
import { useDialogFocus } from "../../components/useDialogFocus";

/** Admin (brief section 8.10): user list + disable only, against the
 * real M11 admin endpoints. Non-admins get the backend's refusal as a
 * fail-closed error state. */
export function AdminScreen({ currentUserId }: { currentUserId?: string } = {}) {
  const { t, i18n } = useTranslation();
  const [users, setUsers] = useState<UserProfile[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [confirming, setConfirming] = useState<UserProfile | null>(null);
  const [statusMessage, setStatusMessage] = useState("");
  const [disabling, setDisabling] = useState(false);
  const [query, setQuery] = useState("");
  const dialogRef = useDialogFocus<HTMLDivElement>(() => setConfirming(null), {
    open: confirming !== null,
  });

  useEffect(() => {
    let active = true;
    void adminListUsers()
      .then((items) => {
        if (active) setUsers(Array.isArray(items) ? items : []);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof ApiError ? err : new ApiError({ code: "network_error", message: "" }, 0),
          );
        }
      });
    return () => {
      active = false;
    };
  }, [attempt]);

  const disable = async (target: UserProfile) => {
    setDisabling(true);
    try {
      const updated = await adminDisableUser(target.id);
      setUsers((prev) => (prev ?? []).map((user) => (user.id === updated.id ? updated : user)));
      setStatusMessage(t("admin.disabledDone", { name: target.name }));
      setConfirming(null);
    } catch (err) {
      setError(
        err instanceof ApiError ? err : new ApiError({ code: "network_error", message: "" }, 0),
      );
    } finally {
      setDisabling(false);
    }
  };

  const visibleUsers = (users ?? []).filter((user) => {
    const needle = query.trim().toLowerCase();
    return (
      !needle ||
      user.name.toLowerCase().includes(needle) ||
      user.email.toLowerCase().includes(needle) ||
      user.role.toLowerCase().includes(needle)
    );
  });

  return (
    <section className="screen stack" aria-label={t("admin.heading")}>
      <div>
        <h1 className="screen-heading">{t("admin.heading")}</h1>
        <p className="muted">{t("admin.subheading")}</p>
      </div>
      {statusMessage ? <p role="status">{statusMessage}</p> : null}
      {users !== null && !error ? (
        <>
          <p role="status">
            {t("admin.summary", {
              total: users.length,
              active: users.filter((user) => user.is_active).length,
              disabled: users.filter((user) => !user.is_active).length,
              unverified: users.filter((user) => !user.email_verified).length,
            })}
          </p>
          <label className="ws-field">
            <span>{t("admin.searchLabel")}</span>
            <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
        </>
      ) : null}
      {error ? (
        <ErrorState
          message={`${t("admin.error")} ${error.displayMessage((key: string) => t(key), i18n.language)}`}
          requestId={error.requestId !== "-" ? error.requestId : undefined}
          retryLabel={t("common.retry")}
          onRetry={() => {
            setError(null);
            setUsers(null);
            setAttempt((count) => count + 1);
          }}
        />
      ) : users === null ? (
        <LoadingSkeleton lines={4} label={t("admin.loading")} />
      ) : users.length === 0 ? (
        <p role="status" className="panel">
          {t("admin.empty")}
        </p>
      ) : visibleUsers.length === 0 ? (
        <p role="status" className="panel">
          {t("admin.noMatch")}
        </p>
      ) : (
        <div
          className="panel table-scroll"
          tabIndex={0}
          role="region"
          aria-label={t("admin.heading")}
        >
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("admin.name")}</th>
                <th>{t("admin.email")}</th>
                <th>{t("admin.role")}</th>
                <th>{t("admin.status")}</th>
                <th>{t("auth.verifyEmail")}</th>
                <th>{t("admin.disable")}</th>
              </tr>
            </thead>
            <tbody>
              {visibleUsers.map((user) => (
                <tr key={user.id}>
                  <td>{user.name}</td>
                  <td>{user.email}</td>
                  <td>{user.role === "Admin" ? t("auth.roleAdmin") : t("auth.roleUser")}</td>
                  <td>{user.is_active ? t("admin.active") : t("admin.disabled")}</td>
                  <td>{user.email_verified ? t("admin.verified") : t("admin.unverified")}</td>
                  <td>
                    {user.id === currentUserId ? (
                      <span className="muted">{t("admin.you")}</span>
                    ) : user.is_active ? (
                      <button
                        type="button"
                        className="btn-ghost"
                        onClick={() => setConfirming(user)}
                      >
                        {t("admin.disable")}
                      </button>
                    ) : (
                      <span className="muted">{t("admin.disabled")}</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {confirming ? (
        <div className="command-backdrop">
          <div
            ref={dialogRef}
            tabIndex={-1}
            className="modal-glass stack"
            role="dialog"
            aria-modal="true"
            aria-label={t("admin.disableConfirm", { name: confirming.name })}
          >
            <p>{t("admin.disableConfirm", { name: confirming.name })}</p>
            <div className="row">
              <button type="button" className="btn-ghost" onClick={() => setConfirming(null)}>
                {t("admin.cancel")}
              </button>
              <button
                type="button"
                className="btn-danger"
                disabled={disabling}
                onClick={() => void disable(confirming)}
              >
                {disabling ? t("auth.pleaseWait") : t("admin.confirmDisable")}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
