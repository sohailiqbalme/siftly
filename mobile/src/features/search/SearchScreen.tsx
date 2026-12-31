import { useEffect, useRef, useState } from "react";
import { Pressable, StyleSheet, TextInput, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import { localizedSearchNotice } from "@siftly/shared";
import { Icon } from "../../components/Icon";
import { ApiError, searchCompanies, type Company } from "../../api/apiClient";
import { ErrorWithRetry } from "../../components/ErrorWithRetry";
import { pressedStyle } from "../../components/pressedStyle";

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
    clearButton: {
      alignSelf: "flex-start",
      justifyContent: "center",
      marginTop: 4,
      minHeight: 44,
      paddingHorizontal: 8,
    },
    clearText: { color: palette.olive, fontSize: 15, fontWeight: "600" },
    input: {
      backgroundColor: palette.panel,
      color: palette.text,
      borderColor: palette.textMuted,
      borderRadius: 4,
      borderWidth: 1,
      fontSize: 16,
      marginTop: 8,
      minHeight: 44,
      paddingHorizontal: 12,
    },
    result: { fontSize: 16, marginTop: 8 },
    // Degraded-search notice (BUG-02): same honest banner tokens as
    // the web search notice — the results below may be incomplete.
    notice: {
      backgroundColor: palette.beige,
      borderColor: palette.border,
      borderRadius: 12,
      borderWidth: 1,
      fontSize: 14,
      fontWeight: "600",
      marginTop: 12,
      paddingHorizontal: 16,
      paddingVertical: 12,
    },
  });
}

export function SearchScreen({ onSelect }: { onSelect: (company: Company) => void }) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const [query, setQuery] = useState("");
  const [companies, setCompanies] = useState<Company[] | null>(null);
  /** Bilingual degraded-search notice from the last search (BUG-02):
   * set only when the backend says part of the search could not be
   * checked, so the results below may be incomplete. */
  const [searchNotice, setSearchNotice] = useState<{
    notice: string | null;
    noticeUr: string | null;
    state?: string;
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [requestId, setRequestId] = useState("");
  const [searchedQuery, setSearchedQuery] = useState("");
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const handleSearch = () => {
    const trimmed = query.trim();
    if (trimmed === "") {
      return;
    }
    setLoading(true);
    setErrorMessage("");
    setRequestId("");
    // The previous search's notice does not describe this one.
    setSearchNotice(null);
    setSearchedQuery(trimmed);
    void (async () => {
      try {
        const outcome = await searchCompanies(trimmed);
        if (mountedRef.current) {
          setCompanies(outcome.companies);
          setSearchNotice({
            notice: outcome.notice,
            noticeUr: outcome.noticeUr,
            state: outcome.state,
          });
        }
      } catch (err) {
        if (!mountedRef.current) return;
        setCompanies(null);
        setSearchNotice(null);
        if (err instanceof ApiError) {
          setErrorMessage(err.localizedMessage(i18n.language));
          setRequestId(err.requestId !== "-" ? err.requestId : "");
        } else {
          setErrorMessage(t("auth.genericError"));
        }
      } finally {
        if (mountedRef.current) setLoading(false);
      }
    })();
  };

  // Current language's notice, falling back to the other language;
  // null when the backend sent neither (the search ran in full).
  const noticeText = searchNotice
    ? localizedSearchNotice(searchNotice.notice, searchNotice.noticeUr, i18n.language)
    : null;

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
        placeholderTextColor={palette.textMuted}
        value={query}
        onChangeText={setQuery}
        autoComplete="off"
        autoCapitalize="none"
        autoCorrect={false}
        returnKeyType="search"
        onSubmitEditing={handleSearch}
        style={styles.input}
      />
      {query !== "" ? (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t("search.clear")}
          onPress={() => {
            setQuery("");
            setCompanies(null);
            setSearchNotice(null);
            setErrorMessage("");
            setRequestId("");
            setSearchedQuery("");
          }}
          style={({ pressed }: { pressed: boolean }) => [styles.clearButton, pressedStyle(pressed)]}
        >
          <Text style={styles.clearText}>{t("search.clear")}</Text>
        </Pressable>
      ) : null}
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
        <ErrorWithRetry message={errorMessage} onRetry={handleSearch} retryDisabled={loading} />
      ) : null}
      {requestId ? <Text>{t("auth.requestId", { id: requestId })}</Text> : null}
      {noticeText !== null && !loading && !errorMessage ? (
        <Text accessibilityLiveRegion="polite" style={styles.notice}>
          {noticeText}
        </Text>
      ) : null}
      {companies !== null && !loading && !errorMessage ? (
        companies.length === 0 ? (
          <Text>
            {searchNotice?.state === "degraded_no_match"
              ? t("search.degradedNoMatch")
              : t("search.noResultsFor", { query: searchedQuery })}
          </Text>
        ) : (
          <View>
            <Text accessibilityRole="header">{t("search.resultsHeading")}</Text>
            {companies.map((company) => (
              <View key={company.company_id}>
                <Text style={styles.result}>
                  {company.name} — {company.sector}
                </Text>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={`${t("search.select")} ${company.name}`}
                  onPress={() => onSelect(company)}
                  style={({ pressed }: { pressed: boolean }) => [
                    styles.button,
                    pressedStyle(pressed),
                  ]}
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
