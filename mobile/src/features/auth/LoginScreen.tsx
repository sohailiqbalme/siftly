import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import { AuthApiError, loginAccount, type UserProfile } from "./authClient";

const styles = StyleSheet.create({
  button: {
    backgroundColor: "#dbeafe",
    borderColor: "#005fcc",
    borderRadius: 8,
    borderWidth: 1,
    marginTop: 8,
    minHeight: 44,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  buttonContent: { alignItems: "center", flexDirection: "row", gap: 8 },
  buttonDisabled: {
    backgroundColor: "#e8e8e8",
    borderColor: "#888888",
  },
  buttonPressed: {
    opacity: 0.7,
  },
  buttonText: { fontSize: 16, fontWeight: "600" },
  error: { color: "#b00020", fontSize: 14, fontWeight: "bold", marginTop: 8 },
  heading: { fontSize: 20, fontWeight: "bold" },
  input: {
    borderColor: "#888888",
    borderRadius: 8,
    borderWidth: 1,
    marginTop: 4,
    minHeight: 44,
    paddingHorizontal: 12,
    paddingVertical: 8,
  },
  label: { fontSize: 16, fontWeight: "bold", marginTop: 8 },
});

/** Sign-in only. Register, password reset, email verification and the
 * profile stay web-only for now (D56). */
export function LoginScreen({ onSignedIn }: { onSignedIn: (user: UserProfile) => void }) {
  const { t, i18n } = useTranslation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const submit = () => {
    if (email.trim() === "" || password === "" || submitting) {
      if (email.trim() === "") {
        setError(t("auth.errorEmailInvalid"));
      } else if (password === "") {
        setError(t("auth.errorPasswordTooShort", { min: 8 }));
      }
      return;
    }
    setSubmitting(true);
    setError("");
    void loginAccount({ email: email.trim(), password }).then(
      (user) => {
        setSubmitting(false);
        onSignedIn(user);
      },
      (err: unknown) => {
        setError(
          err instanceof AuthApiError
            ? err.localizedMessage(i18n.language)
            : t("auth.genericError"),
        );
        setSubmitting(false);
      },
    );
  };

  return (
    <View accessibilityLabel={t("auth.accountAccess")}>
      <Text accessibilityRole="header" style={styles.heading}>
        {t("auth.loginHeading")}
      </Text>
      {error ? (
        <Text accessibilityLiveRegion="assertive" style={styles.error}>
          {error}
        </Text>
      ) : null}

      <Text style={styles.label}>{t("auth.email")}</Text>
      <TextInput
        accessibilityLabel={t("auth.email")}
        value={email}
        onChangeText={setEmail}
        autoCapitalize="none"
        keyboardType="email-address"
        style={styles.input}
      />
      <Text style={styles.label}>{t("auth.password")}</Text>
      <TextInput
        accessibilityLabel={t("auth.password")}
        value={password}
        onChangeText={setPassword}
        secureTextEntry
        style={styles.input}
      />
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("auth.signIn")}
        accessibilityState={{ disabled: submitting }}
        onPress={submit}
        disabled={submitting}
        style={({ pressed }: { pressed: boolean }) => [
          styles.button,
          pressed ? styles.buttonPressed : null,
          submitting ? styles.buttonDisabled : null,
        ]}
      >
        <View style={styles.buttonContent}>
          <Icon name="user" />
          <Text style={styles.buttonText}>
            {submitting ? t("auth.pleaseWait") : t("auth.signIn")}
          </Text>
        </View>
      </Pressable>
    </View>
  );
}
