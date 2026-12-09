import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import {
  ApiError,
  askQuestion,
  fetchHistory,
  type AssistantAnswer,
  type AssistantHistoryEntry,
  type Company,
} from "../../api/apiClient";
import { ExplainPanel } from "../analysis/ExplainPanel";

/** Assistant (FR-17): ask a question about one company, see the verified
 * answer with its cited evidence, and browse the saved history for it. */
export function AssistantScreen({
  company,
  onBack,
  onOpenVoice,
}: {
  company: Company;
  onBack: () => void;
  onOpenVoice?: (company: Company) => void;
}) {
  const { t, i18n } = useTranslation();
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AssistantAnswer | null>(null);
  const [asking, setAsking] = useState(false);
  const [askError, setAskError] = useState<ApiError | null>(null);
  const [history, setHistory] = useState<AssistantHistoryEntry[] | null>(null);
  const [historyError, setHistoryError] = useState<ApiError | null>(null);
  const [historyLoading, setHistoryLoading] = useState(true);

  useEffect(() => {
    let active = true;
    void fetchHistory().then(
      (entries) => {
        if (active) {
          setHistory(entries.filter((entry) => entry.company_id === company.company_id));
          setHistoryLoading(false);
        }
      },
      (err: unknown) => {
        if (active) {
          if (err instanceof ApiError) setHistoryError(err);
          setHistoryLoading(false);
        }
      },
    );
    return () => {
      active = false;
    };
  }, [company.company_id]);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const text = question.trim();
    if (text === "" || asking) return;
    setAsking(true);
    setAskError(null);
    setAnswer(null);
    void askQuestion(company.company_id, {
      question: text,
      language: i18n.language === "ur" ? "ur" : "en",
      speakAnswer: false,
    }).then(
      (data) => {
        setAnswer(data);
        setAsking(false);
        void fetchHistory().then(
          (entries) =>
            setHistory(entries.filter((entry) => entry.company_id === company.company_id)),
          () => undefined,
        );
      },
      (err: unknown) => {
        if (err instanceof ApiError) setAskError(err);
        setAsking(false);
      },
    );
  };

  return (
    <section aria-label={t("assistant.heading")}>
      <p>
        <button type="button" onClick={onBack}>
          <Icon name="back" /> {t("common.back")}
        </button>
        {onOpenVoice ? (
          <button type="button" onClick={() => onOpenVoice(company)}>
            <Icon name="microphone" /> {t("voice.heading")}
          </button>
        ) : null}
      </p>
      <h2>
        {t("assistant.heading")} — {company.name}
      </h2>
      <p role="note">{t("app.educationalNotice")}</p>

      <form onSubmit={submit}>
        <label htmlFor="assistant-question">{t("assistant.questionLabel")}</label>
        <input
          id="assistant-question"
          type="text"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder={t("assistant.questionPlaceholder")}
        />
        <button type="submit" disabled={asking || question.trim() === ""}>
          <Icon name="document" /> {t("assistant.askButton")}
        </button>
      </form>

      {asking ? <p role="status">{t("assistant.loading")}</p> : null}
      {askError ? <p role="alert">{askError.localizedMessage(i18n.language)}</p> : null}
      {answer !== null ? <ExplainPanel explanation={answer.answer} /> : null}

      <h3>{t("assistant.historyHeading")}</h3>
      {historyLoading ? <p role="status">{t("assistant.loadingHistory")}</p> : null}
      {historyError ? <p role="alert">{historyError.localizedMessage(i18n.language)}</p> : null}
      {history !== null ? (
        history.length === 0 ? (
          <p>{t("assistant.noHistory")}</p>
        ) : (
          <ul>
            {history.map((entry) => (
              <li key={entry.id}>
                <p>
                  {entry.question} —{" "}
                  {t(
                    entry.input_method === "spoken"
                      ? "assistant.inputMethodSpoken"
                      : "assistant.inputMethodTyped",
                  )}
                </p>
                <p>{entry.answer.answer_text}</p>
              </li>
            ))}
          </ul>
        )
      ) : null}
    </section>
  );
}
