import { useRef, useState, type ElementRef } from "react";
import { Pressable, StyleSheet, TextInput, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import { AuthApiError, loginAccount, type UserProfile } from "./authClient";

function makeStyles(palette: ThemePalette, fonts: ThemeFonts) {
  return StyleSheet.create({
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
    buttonContent: { alignItems: "center", flexDirection: "row", gap: 8 },
    buttonDisabled: {
      backgroundColor: palette.beige,
      borderColor: palette.sage,
    },
    buttonPressed: {
      opacity: 0.7,
    },
    buttonText: { fontSize: 16, fontWeight: "600" },
    error: { color: palette.error, fontSize: 14, fontWeight: "bold", marginTop: 8 },
    heading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold" },
    input: {
      backgroundColor: palette.panel,
      color: palette.text,
      borderColor: palette.sage,
      borderRadius: 12,
      borderWidth: 1,
      fontSize: 16,
      marginTop: 4,
      minHeight: 44,
      paddingHorizontal: 12,
      paddingVertical: 8,
    },
    fieldError: { color: palette.error, fontSize: 14, fontWeight: "bold", marginTop: 4 },
    label: { fontSize: 16, fontWeight: "bold", marginTop: 8 },
  });
}

/** Sign-in form. Password reset / email verification live in the
 * account parity panel below it; register/profile stay web-only (D56). */
export function LoginScreen({ onSignedIn }: { onSignedIn: (user: UserProfile) => void }) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [emailError, setEmailError] = useState("");
  const [passwordError, setPasswordError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const passwordRef = useRef<ElementRef<typeof TextInput>>(null);

  const submit = () => {
    if (submitting) return;
    const emailOk = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
    const passwordOk = password.length >= 8;
    setEmailError(emailOk ? "" : t("auth.errorEmailInvalid"));
    setPasswordError(passwordOk ? "" : t("auth.errorPasswordTooShort", { min: 8 }));
    if (!emailOk || !passwordOk) return;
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
        onChangeText={(value) => {
          setEmail(value);
          if (emailError) setEmailError("");
        }}
        autoCapitalize="none"
        autoComplete="email"
        autoCorrect={false}
        keyboardType="email-address"
        placeholderTextColor={palette.textMuted}
        returnKeyType="next"
        textContentType="emailAddress"
        onSubmitEditing={() => passwordRef.current?.focus()}
        style={styles.input}
      />
      {emailError ? (
        <Text accessibilityLiveRegion="assertive" style={styles.fieldError}>
          {emailError}
        </Text>
      ) : null}
      <Text style={styles.label}>{t("auth.password")}</Text>
      <TextInput
        ref={passwordRef}
        accessibilityLabel={t("auth.password")}
        value={password}
        onChangeText={(value) => {
          setPassword(value);
          if (passwordError) setPasswordError("");
        }}
        autoCapitalize="none"
        autoComplete="current-password"
        placeholderTextColor={palette.textMuted}
        returnKeyType="go"
        secureTextEntry
        textContentType="password"
        onSubmitEditing={submit}
        style={styles.input}
      />
      {passwordError ? (
        <Text accessibilityLiveRegion="assertive" style={styles.fieldError}>
          {passwordError}
        </Text>
      ) : null}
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
