import { useEffect, useState } from "react";
import { Pressable, Share, StyleSheet, TextInput, View } from "react-native";
import { useTranslation } from "react-i18next";
import {
  adminDisableUser,
  adminListUsers,
  createApiKey,
  fetchHistoryExport,
  listApiKeys,
  revokeApiKey,
  runHistoryRetention,
  type AdminUser,
  type ApiKeyMetadata,
} from "../../api/apiClient";
import {
  AuthApiError,
  confirmPasswordReset,
  requestPasswordReset,
  verifyEmailToken,
  type UserProfile,
} from "./authClient";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";

/** Slice-4 account parity panel.
 *
 * Signed out: password-reset request/confirm and email verification
 * (same backend contracts as web; reset request never leaks whether
 * an account exists, verification does not sign in by itself).
 * Signed in: own history export.json + retention run, own API keys
 * (plaintext shown once, never stored), and — Admin role only, as
 * enforced by the backend — the admin user list/disable.
 * Ingest/validation operator actions stay web/operator-only: the
 * ingest endpoint is unauthenticated today and adding an operator
 * surface on mobile needs the recorded auth decision first. */
export function AccountParityPanel({ user }: { user: UserProfile | null }) {
  const { palette, fonts } = useTheme();
  const { t, i18n } = useTranslation();
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmRetention, setConfirmRetention] = useState(false);
  const [keys, setKeys] = useState<ApiKeyMetadata[] | null>(null);
  const [keyName, setKeyName] = useState("");
  const [createdKey, setCreatedKey] = useState("");
  const [adminUsers, setAdminUsers] = useState<AdminUser[] | null>(null);

  const styles = StyleSheet.create({
    heading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold", marginTop: 20 },
    label: { fontSize: 16, fontWeight: "bold", marginTop: 8 },
    small: { color: palette.textMuted, fontSize: 14 },
    error: { color: palette.error, fontSize: 14, fontWeight: "bold", marginTop: 8 },
    input: {
      backgroundColor: palette.panel,
      borderColor: palette.sage,
      borderRadius: 12,
      borderWidth: 1,
      color: palette.text,
      fontSize: 16,
      marginTop: 4,
      minHeight: 44,
      paddingHorizontal: 12,
      paddingVertical: 8,
    },
    button: {
      backgroundColor: palette.softFill,
      borderColor: palette.olive,
      borderRadius: 12,
      borderWidth: 1,
      marginTop: 8,
      minHeight: 44,
      paddingHorizontal: 16,
      paddingVertical: 12,
    },
    buttonText: { fontSize: 16, fontWeight: "600" },
  });

  const fail = (err: unknown, fallback: string) => {
    setError(err instanceof AuthApiError ? err.localizedMessage(i18n.language) : fallback);
  };

  const run = (action: () => Promise<void>, fallback: string) => {
    if (busy) return;
    setBusy(true);
    setError("");
    setMessage("");
    void action()
      .catch((err: unknown) => fail(err, fallback))
      .finally(() => setBusy(false));
  };

  useEffect(() => {
    if (!user) return;
    let active = true;
    void listApiKeys().then(
      (loaded) => {
        if (active) setKeys(loaded);
      },
      () => {
        if (active) setKeys([]);
      },
    );
    if (user.role === "Admin") {
      void adminListUsers().then(
        (loaded) => {
          if (active) setAdminUsers(loaded);
        },
        () => {
          if (active) setAdminUsers([]);
        },
      );
    }
    return () => {
      active = false;
    };
  }, [user]);

  const button = (label: string, onPress: () => void) => (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: busy }}
      disabled={busy}
      onPress={onPress}
      style={({ pressed }: { pressed: boolean }) => [
        styles.button,
        pressed ? { opacity: 0.7 } : null,
      ]}
    >
      <Text style={styles.buttonText}>{busy ? t("auth.pleaseWait") : label}</Text>
    </Pressable>
  );

  if (!user) {
    return (
      <View accessibilityLabel={t("auth.tabReset")}>
        <Text accessibilityRole="header" style={styles.heading}>
          {t("auth.resetHeading")}
        </Text>
        <Text style={styles.small}>{t("auth.resetStep1")}</Text>
        <Text style={styles.label}>{t("auth.email")}</Text>
        <TextInput
          accessibilityLabel={t("auth.email")}
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
          autoComplete="email"
          autoCorrect={false}
          keyboardType="email-address"
          placeholderTextColor={palette.textMuted}
          style={styles.input}
        />
        {button(t("auth.requestPasswordReset"), () =>
          run(async () => {
            await requestPasswordReset(email.trim());
            setMessage(t("parity.resetRequestDone"));
          }, t("auth.genericError")),
        )}
        <Text style={styles.small}>{t("auth.resetStep2")}</Text>
        <Text style={styles.small}>{t("auth.resetTokenHint")}</Text>
        <Text style={styles.label}>{t("auth.token")}</Text>
        <TextInput
          accessibilityLabel={t("auth.token")}
          value={token}
          onChangeText={setToken}
          autoCapitalize="none"
          autoCorrect={false}
          placeholderTextColor={palette.textMuted}
          style={styles.input}
        />
        <Text style={styles.label}>{t("auth.newPassword")}</Text>
        <TextInput
          accessibilityLabel={t("auth.newPassword")}
          value={newPassword}
          onChangeText={setNewPassword}
          autoCapitalize="none"
          autoComplete="new-password"
          placeholderTextColor={palette.textMuted}
          secureTextEntry
          style={styles.input}
        />
        {button(t("auth.confirmPasswordReset"), () =>
          run(async () => {
            await confirmPasswordReset({ token: token.trim(), new_password: newPassword });
            setNewPassword("");
            setMessage(t("auth.resetSuccessBody"));
          }, t("auth.genericError")),
        )}
        <Text accessibilityRole="header" style={styles.heading}>
          {t("auth.verifyHeading")}
        </Text>
        <Text style={styles.small}>{t("auth.verificationNotice")}</Text>
        {button(t("auth.verifyEmail"), () =>
          run(async () => {
            await verifyEmailToken(token.trim());
            setMessage(t("parity.verifyDone"));
          }, t("auth.genericError")),
        )}
        {message ? <Text accessibilityLiveRegion="polite">{message}</Text> : null}
        {error ? (
          <Text accessibilityLiveRegion="assertive" style={styles.error}>
            {error}
          </Text>
        ) : null}
      </View>
    );
  }

  return (
    <View accessibilityLabel={t("parity.historyHeading")}>
      <Text accessibilityRole="header" style={styles.heading}>
        {t("parity.historyHeading")}
      </Text>
      {button(t("parity.historyExport"), () =>
        run(async () => {
          const exported = await fetchHistoryExport();
          setMessage(t("parity.historyExportReady", { bytes: exported.byteLength }));
          if (exported.text) {
            await Share.share({ title: exported.filename, message: exported.text });
          }
        }, t("parity.retentionError")),
      )}
      {confirmRetention ? (
        <>
          <Text>{t("parity.retentionConfirm")}</Text>
          {button(t("parity.confirm"), () =>
            run(async () => {
              const result = await runHistoryRetention();
              setConfirmRetention(false);
              setMessage(
                t("parity.retentionDone", {
                  deleted: result.deleted,
                  kept: result.kept,
                  days: result.retention_days,
                }),
              );
            }, t("parity.retentionError")),
          )}
          {button(t("parity.cancel"), () => setConfirmRetention(false))}
        </>
      ) : (
        button(t("parity.retentionRun"), () => setConfirmRetention(true))
      )}

      <Text accessibilityRole="header" style={styles.heading}>
        {t("parity.apiKeysHeading")}
      </Text>
      <Text style={styles.small}>{t("parity.apiKeysNote")}</Text>
      {keys !== null && keys.length === 0 ? <Text>{t("parity.apiKeysEmpty")}</Text> : null}
      {(keys ?? []).map((key) => (
        <View key={key.id}>
          <Text>
            {key.name} — {key.revoked_at ? t("parity.apiKeyRevoked") : t("parity.apiKeyActive")}
          </Text>
          <Text style={styles.small}>
            {t("parity.apiKeyPrefix", { prefix: key.key_prefix })} ·{" "}
            {t("parity.apiKeyCreatedOn", { date: String(key.created_at).slice(0, 10) })}
          </Text>
          {!key.revoked_at
            ? button(`${t("parity.apiKeyRevoke")} ${key.name}`, () =>
                run(async () => {
                  await revokeApiKey(key.id);
                  setKeys(await listApiKeys());
                }, t("parity.apiKeysError")),
              )
            : null}
        </View>
      ))}
      <Text style={styles.label}>{t("parity.apiKeyName")}</Text>
      <TextInput
        accessibilityLabel={t("parity.apiKeyName")}
        value={keyName}
        onChangeText={setKeyName}
        autoCapitalize="none"
        autoCorrect={false}
        placeholderTextColor={palette.textMuted}
        style={styles.input}
      />
      {button(t("parity.apiKeyCreate"), () =>
        run(async () => {
          const created = await createApiKey(keyName.trim());
          setCreatedKey(created.apiKey);
          setKeyName("");
          setKeys(await listApiKeys());
        }, t("parity.apiKeysError")),
      )}
      {createdKey ? (
        <Text accessibilityLiveRegion="polite">
          {t("parity.apiKeyCreated")} {createdKey}
        </Text>
      ) : null}

      {user.role === "Admin" ? (
        <>
          <Text accessibilityRole="header" style={styles.heading}>
            {t("parity.adminHeading")}
          </Text>
          {adminUsers !== null && adminUsers.length === 0 ? (
            <Text>{t("parity.adminEmpty")}</Text>
          ) : null}
          {(adminUsers ?? []).map((adminUser) => (
            <View key={adminUser.id}>
              <Text>
                {adminUser.name} ({adminUser.email}) — {adminUser.role} —{" "}
                {adminUser.is_active ? t("parity.adminActive") : t("parity.adminDisabled")}
              </Text>
              {adminUser.is_active && adminUser.id !== user.id
                ? button(`${t("parity.adminDisable")} ${adminUser.name}`, () =>
                    run(async () => {
                      await adminDisableUser(adminUser.id);
                      setAdminUsers(await adminListUsers());
                    }, t("parity.adminError")),
                  )
                : null}
            </View>
          ))}
        </>
      ) : null}
      {message ? <Text accessibilityLiveRegion="polite">{message}</Text> : null}
      {error ? (
        <Text accessibilityLiveRegion="assertive" style={styles.error}>
          {error}
        </Text>
      ) : null}
    </View>
  );
}
