import { useState } from "react";
import { Pressable, StyleSheet, TextInput, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import { ApiError, searchCompanies, type Company } from "../../api/apiClient";

function makeStyles(palette: ThemePalette, fonts: ThemeFonts) {
  return StyleSheet.create({
    button: {
      backgroundColor: palette.softFill,
      borderColor: palette.olive,
      borderRadius: 12,
      borderWidth: 1,
      marginTop: 12,
      minHeight: 44,
      paddingHorizontal: 16,
      paddingVertical: 12,
    },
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
    headingRow: { alignItems: "center", flexDirection: "row", gap: 8 },
    input: {
      backgroundColor: palette.panel,
      color: palette.text,
      borderColor: palette.textMuted,
      borderRadius: 4,
      borderWidth: 1,
      marginTop: 8,
      minHeight: 44,
      paddingHorizontal: 12,
    },
    result: { fontSize: 16, marginTop: 8 },
  });
}

export function SearchScreen({ onSelect }: { onSelect: (company: Company) => void }) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const [query, setQuery] = useState("");
  const [companies, setCompanies] = useState<Company[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [requestId, setRequestId] = useState("");

  const handleSearch = () => {
    const trimmed = query.trim();
    if (trimmed === "") {
      return;
    }
    setLoading(true);
    setErrorMessage("");
    setRequestId("");
    void (async () => {
      try {
        setCompanies(await searchCompanies(trimmed));
      } catch (err) {
        setCompanies(null);
        if (err instanceof ApiError) {
          setErrorMessage(err.localizedMessage(i18n.language));
          setRequestId(err.requestId !== "-" ? err.requestId : "");
        } else {
          setErrorMessage(t("auth.genericError"));
        }
      } finally {
        setLoading(false);
      }
    })();
  };

  return (
    <View accessibilityLabel={t("search.heading")}>
      <View style={styles.headingRow}>
        <Icon name="search" />
        <Text accessibilityRole="header" style={styles.heading}>
          {t("search.heading")}
        </Text>
      </View>
      <Text>{t("search.label")}</Text>
      <TextInput
        accessibilityLabel={t("search.label")}
        placeholder={t("search.placeholder")}
        value={query}
        onChangeText={setQuery}
        style={styles.input}
      />
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("search.button")}
        accessibilityState={{ disabled: query.trim() === "" || loading }}
        onPress={handleSearch}
        disabled={query.trim() === "" || loading}
        style={({ pressed }: { pressed: boolean }) => [
          styles.button,
          pressed ? styles.buttonPressed : null,
          query.trim() === "" || loading ? styles.buttonDisabled : null,
        ]}
      >
        <Text style={styles.buttonText}>{t("search.button")}</Text>
      </Pressable>
      {loading ? <Text accessibilityLiveRegion="polite">{t("search.loading")}</Text> : null}
      {errorMessage ? (
        <Text accessibilityLiveRegion="assertive" style={styles.error}>
          {errorMessage}
        </Text>
      ) : null}
      {requestId ? <Text>{t("auth.requestId", { id: requestId })}</Text> : null}
      {companies !== null && !loading && !errorMessage ? (
        companies.length === 0 ? (
          <Text>{t("search.noResults")}</Text>
        ) : (
          <View>
            <Text accessibilityRole="header">{t("search.resultsHeading")}</Text>
            {companies.map((company) => (
              <View key={company.company_id}>
                <Text style={styles.result}>
                  {company.name} — {company.sector} ({company.market_code})
                </Text>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={`${t("search.select")} ${company.name}`}
                  onPress={() => onSelect(company)}
                  style={styles.button}
                >
                  <Text style={styles.buttonText}>{t("search.select")}</Text>
                </Pressable>
              </View>
            ))}
          </View>
        )
      ) : null}
    </View>
  );
}
