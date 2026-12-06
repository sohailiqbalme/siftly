import { SafeAreaView, StyleSheet, Text, View } from "react-native";
import { useTranslation } from "react-i18next";
import "./src/i18n";

const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: "center", padding: 24 },
  subtitle: { fontSize: 16, marginTop: 8 },
  title: { fontSize: 24, fontWeight: "bold" },
});

export default function App() {
  const { t } = useTranslation();
  return (
    <SafeAreaView style={styles.container}>
      <View>
        <Text style={styles.title}>{t("app.title")}</Text>
        <Text style={styles.subtitle}>{t("app.subtitle")}</Text>
      </View>
    </SafeAreaView>
  );
}
