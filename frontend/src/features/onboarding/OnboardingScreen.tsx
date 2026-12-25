import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import { ApiError, listCompanies } from "../../api/client";
import type { CompanyListItem } from "../../api/types";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../components/ScreenStates";
import {
  clearOnboardingStep,
  getExperienceLevel,
  getOnboardingStep,
  setOnboardingStep,
  getVoiceLanguage,
  markOnboardingDone,
  setExperienceLevel,
  setVoiceLanguage,
  type ExperienceLevel,
} from "../settings/preferences";

const LEVELS: { level: ExperienceLevel; titleKey: string; bodyKey: string }[] = [
  { level: "student", titleKey: "onboarding.levelStudent", bodyKey: "onboarding.levelStudentBody" },
  {
    level: "non-expert",
    titleKey: "onboarding.levelNonExpert",
    bodyKey: "onboarding.levelNonExpertBody",
  },
  {
    level: "intermediate",
    titleKey: "onboarding.levelIntermediate",
    bodyKey: "onboarding.levelIntermediateBody",
  },
];

/** Onboarding, 3 skippable steps (brief section 7.3). Client/device
 * state only, recorded honestly in the copy: language applies now,
 * voice language and experience save on this device, company picks go
 * to the device watchlist. No preference endpoint exists yet. */
export function OnboardingScreen({
  watchlist,
  onToggleWatchlist,
  onFinish,
}: {
  watchlist: string[];
  onToggleWatchlist: (ticker: string) => void;
  onFinish: () => void;
}) {
  const { t, i18n } = useTranslation();
  const [step, setStepState] = useState(getOnboardingStep);
  const [voiceLanguage, setVoice] = useState<"en" | "ur">(getVoiceLanguage);
  const [level, setLevel] = useState<ExperienceLevel | null>(getExperienceLevel);
  const [companies, setCompanies] = useState<CompanyListItem[] | null>(null);
  const [companiesError, setCompaniesError] = useState<ApiError | null>(null);
  const [companiesAttempt, setCompaniesAttempt] = useState(0);
  const setStep = (next: number) => {
    setStepState(next);
    setOnboardingStep(next);
  };
  const interfaceLanguage = normalizeLanguage(i18n.language);

  useEffect(() => {
    let active = true;
    void listCompanies()
      .then((items) => {
        if (active) setCompanies(items);
      })
      .catch((err: unknown) => {
        if (active) {
          setCompaniesError(
            err instanceof ApiError ? err : new ApiError({ code: "network_error", message: "" }, 0),
          );
        }
      });
    return () => {
      active = false;
    };
  }, [companiesAttempt]);

  const retryCompanies = () => {
    setCompaniesError(null);
    setCompanies(null);
    setCompaniesAttempt((count) => count + 1);
  };

  const sectors = useMemo(() => {
    const groups = new Map<string, CompanyListItem[]>();
    for (const company of companies ?? []) {
      const group = groups.get(company.sector) ?? [];
      group.push(company);
      groups.set(company.sector, group);
    }
    return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [companies]);

  const finish = () => {
    clearOnboardingStep();
    markOnboardingDone();
    onFinish();
  };

  const languagePills = (
    labelKey: string,
    value: "en" | "ur",
    onPick: (language: "en" | "ur") => void,
  ) => (
    <>
      <p className="label-caps">{t(labelKey)}</p>
      <div className="choice-pills" role="group" aria-label={t(labelKey)}>
        <button type="button" aria-pressed={value === "en"} onClick={() => onPick("en")}>
          {t("auth.languageEn")}
        </button>
        <button type="button" aria-pressed={value === "ur"} onClick={() => onPick("ur")}>
          {t("auth.languageUr")}
        </button>
      </div>
    </>
  );

  return (
    <section className="screen onboarding-card panel stack" aria-label={t("onboarding.heading")}>
      <div>
        <h1 className="screen-heading">{t("onboarding.heading")}</h1>
        <p className="muted small">{t("onboarding.stepOf", { step })}</p>
        <div className="progress-dots" aria-hidden="true">
          {[1, 2, 3].map((dot) => (
            <span key={dot} data-on={dot <= step} />
          ))}
        </div>
      </div>

      {step === 1 ? (
        <div className="stack">
          <h2>{t("onboarding.step1Title")}</h2>
          <p className="muted">{t("onboarding.step1Body")}</p>
          {languagePills(
            "onboarding.interfaceLanguage",
            interfaceLanguage,
            (language) => void i18n.changeLanguage(language),
          )}
          {languagePills("onboarding.voiceLanguage", voiceLanguage, (language) => {
            setVoice(language);
            setVoiceLanguage(language);
          })}
        </div>
      ) : null}

      {step === 2 ? (
        <div className="stack">
          <h2>{t("onboarding.step2Title")}</h2>
          <p className="muted">{t("onboarding.step2Body")}</p>
          {companiesError ? (
            <ErrorState
              message={t("onboarding.step2Error")}
              requestId={companiesError.requestId !== "-" ? companiesError.requestId : undefined}
              retryLabel={t("common.retry")}
              onRetry={retryCompanies}
              error={companiesError}
              waitMessage={(seconds) => t("common.rateLimitedWait", { count: seconds })}
              retryInLabel={(seconds) => t("common.retryIn", { count: seconds })}
            />
          ) : companies === null ? (
            <LoadingSkeleton lines={3} label={t("onboarding.step2Loading")} />
          ) : companies.length === 0 ? (
            <EmptyState
              message={t("onboarding.step2Empty")}
              actionLabel={t("common.retry")}
              onAction={retryCompanies}
            />
          ) : (
            sectors.map(([sector, items]) => (
              <div key={sector}>
                <p className="label-caps">{sector}</p>
                <div className="pick-grid">
                  {items.map((company) => (
                    <button
                      key={company.ticker}
                      type="button"
                      className="pick-chip"
                      aria-pressed={watchlist.includes(company.ticker)}
                      onClick={() => onToggleWatchlist(company.ticker)}
                    >
                      {company.ticker}
                    </button>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>
      ) : null}

      {step === 3 ? (
        <div className="stack">
          <h2>{t("onboarding.step3Title")}</h2>
          <p className="muted">{t("onboarding.step3Body")}</p>
          {LEVELS.map((item) => (
            <button
              key={item.level}
              type="button"
              className="panel"
              style={{
                textAlign: "start",
                borderColor: level === item.level ? "var(--color-olive)" : undefined,
                borderWidth: level === item.level ? 2 : 1,
              }}
              aria-pressed={level === item.level}
              onClick={() => {
                setLevel(item.level);
                setExperienceLevel(item.level);
              }}
            >
              <strong>{t(item.titleKey)}</strong>
              <span className="muted" style={{ display: "block" }}>
                {t(item.bodyKey)}
              </span>
            </button>
          ))}
        </div>
      ) : null}

      <p className="honest-note">{t("onboarding.savedNote")}</p>
      <div className="row-between">
        <button type="button" className="btn-ghost" onClick={finish}>
          {t("onboarding.skip")}
        </button>
        <div className="row">
          {step > 1 ? (
            <button type="button" className="btn-ghost" onClick={() => setStep(step - 1)}>
              {t("onboarding.back")}
            </button>
          ) : null}
          {step < 3 ? (
            <button type="button" className="btn-accent" onClick={() => setStep(step + 1)}>
              {t("onboarding.next")}
            </button>
          ) : (
            <button type="button" className="btn-accent" onClick={finish}>
              {t("onboarding.finish")}
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
