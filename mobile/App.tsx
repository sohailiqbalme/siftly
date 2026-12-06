import { useEffect } from "react";
import { I18nManager, Pressable, SafeAreaView, StyleSheet, Text, View } from "react-native";
import { useTranslation } from "react-i18next";
import { getTextDirection, isRtlLanguage, normalizeLanguage } from "@siftly/i18n";
import "./src/i18n";

const styles = StyleSheet.create({
  button: { marginTop: 16, paddingVertical: 8 },
  buttonText: { fontSize: 16, fontWeight: "600" },
  container: { flex: 1, justifyContent: "center", padding: 24 },
  subtitle: { fontSize: 16, marginTop: 8 },
  title: { fontSize: 24, fontWeight: "bold" },
});

export default function App() {
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);
  const direction = getTextDirection(activeLanguage);

  useEffect(() => {
    const shouldBeRtl = isRtlLanguage(activeLanguage);
    if (I18nManager.isRTL !== shouldBeRtl) {
      I18nManager.forceRTL(shouldBeRtl);
    }
  }, [activeLanguage]);

  const switchLanguage = () => {
    const nextLanguage = activeLanguage === "en" ? "ur" : "en";
    I18nManager.forceRTL(isRtlLanguage(nextLanguage));
    void i18n.changeLanguage(nextLanguage);
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={{ direction }}>
        <Text style={styles.title}>{t("app.title")}</Text>
        <Text style={styles.subtitle}>{t("app.subtitle")}</Text>
        <Pressable accessibilityRole="button" onPress={switchLanguage} style={styles.button}>
          <Text style={styles.buttonText}>{t("app.switchLanguage")}</Text>
        </Pressable>
      </View>
    </SafeAreaView>
  );
}
