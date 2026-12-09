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
  buttonText: { fontSize: 16, fontWeight: "600" },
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
      if (email.trim() === "") setError(t("auth.errorEmailInvalid"));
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
      <Text style={styles.heading}>{t("auth.loginHeading")}</Text>
      {error ? <Text>{error}</Text> : null}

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
        onPress={submit}
        disabled={submitting}
        style={styles.button}
      >
        <View>
          <Icon name="user" />
          <Text style={styles.buttonText}>
            {submitting ? t("auth.pleaseWait") : t("auth.signIn")}
          </Text>
        </View>
      </Pressable>
    </View>
  );
}
