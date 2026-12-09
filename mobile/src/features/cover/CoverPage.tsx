import { Pressable, StyleSheet, Text, View } from "react-native";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";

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
  sectionHeading: { fontSize: 18, fontWeight: "bold", marginTop: 16 },
});

/** Public cover page (FR-20): project info, how it works, limits and the
 * educational notice. Deep analysis stays behind login. */
export function CoverPage({ onGoToLogin }: { onGoToLogin: () => void }) {
  const { t } = useTranslation();
  const steps = t("cover.howSteps", { returnObjects: true }) as unknown as string[];
  return (
    <View accessibilityLabel={t("cover.heading")}>
      <Text style={styles.heading}>{t("app.title")}</Text>
      <Text>{t("app.subtitle")}</Text>

      <Text style={styles.sectionHeading}>{t("cover.projectHeading")}</Text>
      <Text>{t("cover.projectText")}</Text>

      <Text style={styles.sectionHeading}>{t("cover.whatHeading")}</Text>
      <Text>{t("cover.whatText")}</Text>

      <Text style={styles.sectionHeading}>{t("cover.howHeading")}</Text>
      {steps.map((step) => (
        <Text key={step}>• {step}</Text>
      ))}

      <Text style={styles.sectionHeading}>{t("cover.limitsHeading")}</Text>
      <Text>{t("cover.limitsText")}</Text>
      <Text>{t("app.educationalNotice")}</Text>

      <Text style={styles.sectionHeading}>{t("cover.loginHeading")}</Text>
      <Text>{t("cover.loginText")}</Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("gate.title")}
        onPress={onGoToLogin}
        style={styles.button}
      >
        <View>
          <Icon name="user" />
          <Text style={styles.buttonText}>{t("gate.title")}</Text>
        </View>
      </Pressable>
    </View>
  );
}
