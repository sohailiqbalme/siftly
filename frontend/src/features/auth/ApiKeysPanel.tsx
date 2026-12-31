import { useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { createApiKey, listApiKeys, revokeApiKey, type ApiKeyMetadata } from "../../api/client";

/** Own API keys (FR-22.4, slice-4 parity): list metadata, create
 * (plaintext shown once, never stored in state beyond display),
 * revoke. Backend stores only the hash and enforces ownership. */
export function ApiKeysPanel() {
  const { t } = useTranslation();
  const [keys, setKeys] = useState<ApiKeyMetadata[] | null>(null);
  const [name, setName] = useState("");
  const [createdKey, setCreatedKey] = useState("");
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    void listApiKeys().then(
      (loaded) => {
        if (active) setKeys(loaded);
      },
      () => {
        if (active) {
          setKeys([]);
          setError(true);
        }
      },
    );
    return () => {
      active = false;
    };
  }, []);

  const handleCreate = async (event: FormEvent) => {
    event.preventDefault();
    if (busy || name.trim() === "") return;
    setBusy(true);
    setError(false);
    try {
      const created = await createApiKey(name.trim());
      setCreatedKey(created.apiKey);
      setName("");
      setKeys(await listApiKeys());
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  const handleRevoke = async (keyId: string) => {
    if (busy) return;
    setBusy(true);
    setError(false);
    try {
      await revokeApiKey(keyId);
      setKeys(await listApiKeys());
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack">
      <h3>{t("parity.apiKeysHeading")}</h3>
      <p className="muted">{t("parity.apiKeysNote")}</p>
      {error ? (
        <p role="alert" className="muted">
          {t("parity.apiKeysError")}
        </p>
      ) : null}
      {keys !== null && keys.length === 0 ? (
        <p className="muted">{t("parity.apiKeysEmpty")}</p>
      ) : null}
      {(keys ?? []).map((key) => (
        <div key={key.id} className="row">
          <span>
            {key.name} — {key.revoked_at ? t("parity.apiKeyRevoked") : t("parity.apiKeyActive")} ·{" "}
            {t("parity.apiKeyPrefix", { prefix: key.key_prefix })} ·{" "}
            {t("parity.apiKeyCreatedOn", { date: key.created_at.slice(0, 10) })}
          </span>
          {!key.revoked_at ? (
            <button
              type="button"
              className="btn-ghost"
              disabled={busy}
              aria-label={`${t("parity.apiKeyRevoke")} ${key.name}`}
              onClick={() => void handleRevoke(key.id)}
            >
              {t("parity.apiKeyRevoke")}
            </button>
          ) : null}
        </div>
      ))}
      <form onSubmit={(event) => void handleCreate(event)} className="stack">
        <div className="field">
          <label htmlFor="key-name">{t("parity.apiKeyName")}</label>
          <input
            id="key-name"
            type="text"
            value={name}
            maxLength={80}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <div className="row">
          <button type="submit" className="btn-accent" disabled={busy || name.trim() === ""}>
            {busy ? t("auth.pleaseWait") : t("parity.apiKeyCreate")}
          </button>
        </div>
      </form>
      {createdKey ? (
        <p role="status">
          {t("parity.apiKeyCreated")} <code>{createdKey}</code>
        </p>
      ) : null}
    </div>
  );
}
