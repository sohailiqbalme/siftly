import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { GlossaryList } from "../../components/GlossaryList";
import { Icon } from "../../components/Icon";
import { LESSON_STRUCTURE } from "./lessonCatalogue";
import { clearLearnProgress, readLearnProgress, writeLearnProgress } from "./learnProgress";

type Lesson = {
  id: string;
  title: string;
  aim: string;
  note?: string;
  question: string;
  options: string[];
  answer: number;
  why: string;
};

type CatalogueFormula = {
  id: string;
  name: string;
  measures: string;
  formula: string;
  inputs: string;
  source: string;
  example: string;
};

type CatalogueRiskRule = {
  id: string;
  name: string;
  checks: string;
  test: string;
  threshold: "provisional" | "none";
  source: string;
};

/** Learn path (brief 8.6): 14 short lessons derived only from the
 * published formula catalogue, the 8 risk rules, the pipeline and the
 * standing limits — lesson bodies render those catalogue entries
 * unchanged. Progress is device state only and the page says so. */
export function LearnScreen() {
  const { t } = useTranslation();
  const lessons = t("learn.lessons", { returnObjects: true }) as unknown as Lesson[];
  const formulas = t("docs.formulas", { returnObjects: true }) as unknown as CatalogueFormula[];
  const riskRules = t("docs.riskRules", { returnObjects: true }) as unknown as CatalogueRiskRule[];
  const steps = t("cover.howSteps", { returnObjects: true }) as unknown as string[];
  // Same five-step pipeline as Docs: Evidence and Explanation as one
  // step, both sentences kept word for word.
  const pipelineSteps = [...steps.slice(0, 4), `${steps[4]} ${steps[5]}`];

  const [doneIds, setDoneIds] = useState<string[]>(() => readLearnProgress());
  const [openId, setOpenId] = useState<string | null>(null);
  const [picked, setPicked] = useState<number | null>(null);
  const lessonHeadingRef = useRef<HTMLHeadingElement>(null);

  const openIndex = LESSON_STRUCTURE.findIndex((entry) => entry.id === openId);
  const openStructure = openIndex >= 0 ? LESSON_STRUCTURE[openIndex] : null;
  const openLesson = openStructure
    ? (lessons.find((lesson) => lesson.id === openStructure.id) ?? null)
    : null;
  const doneCount = LESSON_STRUCTURE.filter((entry) => doneIds.includes(entry.id)).length;

  useEffect(() => {
    if (openLesson) {
      lessonHeadingRef.current?.focus();
    }
  }, [openLesson]);

  const openLessonById = (id: string) => {
    setOpenId(id);
    setPicked(null);
  };

  const markDone = (id: string) => {
    if (doneIds.includes(id)) {
      return;
    }
    const next = [...doneIds, id];
    setDoneIds(next);
    writeLearnProgress(next);
  };

  const resetProgress = () => {
    setDoneIds([]);
    clearLearnProgress();
  };

  if (openStructure && openLesson) {
    const lessonFormulas = openStructure.formulaIds
      .map((id) => formulas.find((formula) => formula.id === id))
      .filter((formula): formula is CatalogueFormula => formula !== undefined);
    const lessonRules = openStructure.riskRuleIds
      .map((id) => riskRules.find((rule) => rule.id === id))
      .filter((rule): rule is CatalogueRiskRule => rule !== undefined);
    const isDone = doneIds.includes(openLesson.id);
    const nextStructure = LESSON_STRUCTURE[openIndex + 1];
    const answeredCorrectly = picked !== null && picked === openLesson.answer;

    return (
      <section className="screen stack" aria-label={openLesson.title}>
        <p>
          <button type="button" className="pill" onClick={() => setOpenId(null)}>
            <Icon name="back" /> {t("learn.backToPath")}
          </button>
        </p>
        <div className="page-head">
          <p className="label-caps">
            {t("learn.lessonNumber", { number: openIndex + 1 })} · {t("learn.minutes")}
            {isDone ? ` · ${t("learn.done")}` : ""}
          </p>
          <h1 className="screen-heading" ref={lessonHeadingRef} tabIndex={-1}>
            {openLesson.title}
          </h1>
          <p className="muted">{openLesson.aim}</p>
        </div>
        {openLesson.note ? (
          <p role="note" className="honest-note">
            {openLesson.note}
          </p>
        ) : null}

        {openStructure.body === "pipeline" ? (
          <section aria-label={t("learn.pipelineHeading")} className="panel">
            <h2>{t("learn.pipelineHeading")}</h2>
            <ol>
              {pipelineSteps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
          </section>
        ) : null}

        {openStructure.body === "limits" ? (
          <section aria-label={t("learn.limitsHeading")} className="panel">
            <h2>{t("learn.limitsHeading")}</h2>
            <p>{t("docs.limitsText")}</p>
            <p role="note">{t("app.educationalNotice")}</p>
          </section>
        ) : null}

        {lessonFormulas.length > 0 ? (
          <section aria-label={t("learn.formulasHeading")}>
            <h2>{t("learn.formulasHeading")}</h2>
            <div className="card-grid">
              {lessonFormulas.map((formula) => (
                <article key={formula.id} className="panel">
                  <h3>{formula.name}</h3>
                  <dl>
                    <dt>{t("docs.whatItMeasures")}</dt>
                    <dd>{formula.measures}</dd>
                    <dt>{t("docs.formula")}</dt>
                    <dd className="number">{formula.formula}</dd>
                    <dt>{t("docs.inputs")}</dt>
                    <dd>{formula.inputs}</dd>
                    <dt>{t("docs.source")}</dt>
                    <dd>{formula.source}</dd>
                    <dt>{t("docs.example")}</dt>
                    <dd>
                      {formula.example} {t("docs.exampleNote")}
                    </dd>
                  </dl>
                </article>
              ))}
            </div>
          </section>
        ) : null}

        {lessonRules.length > 0 ? (
          <section aria-label={t("learn.riskRulesHeading")}>
            <h2>{t("learn.riskRulesHeading")}</h2>
            <div className="card-grid">
              {lessonRules.map((rule) => (
                <article key={rule.id} className="panel">
                  <h3>
                    {rule.name} ({rule.id})
                  </h3>
                  <dl>
                    <dt>{t("docs.whatItChecks")}</dt>
                    <dd>{rule.checks}</dd>
                    <dt>{t("docs.test")}</dt>
                    <dd>{rule.test}</dd>
                    <dt>{t("docs.threshold")}</dt>
                    <dd>
                      {rule.threshold === "provisional"
                        ? t("docs.thresholdProvisional")
                        : t("docs.thresholdNone")}
                    </dd>
                    <dt>{t("docs.source")}</dt>
                    <dd>{rule.source}</dd>
                  </dl>
                </article>
              ))}
            </div>
          </section>
        ) : null}

        <section aria-label={t("learn.checkHeading")} className="panel stack">
          <h2>{t("learn.checkHeading")}</h2>
          <p>{openLesson.question}</p>
          <div className="stack" role="group" aria-label={openLesson.question}>
            {openLesson.options.map((option, index) => (
              <button
                key={option}
                type="button"
                className="btn-ghost learn-option"
                aria-pressed={picked === index}
                onClick={() => setPicked(index)}
              >
                {option}
              </button>
            ))}
          </div>
          {picked !== null ? (
            <p role="status" className="honest-note">
              {answeredCorrectly
                ? `${t("learn.checkCorrect")} ${openLesson.why}`
                : t("learn.checkWrong")}
            </p>
          ) : null}
          <div className="row">
            <button
              type="button"
              className="btn-accent"
              disabled={isDone}
              onClick={() => markDone(openLesson.id)}
            >
              <Icon name="check" /> {isDone ? t("learn.markedDone") : t("learn.markDone")}
            </button>
            {nextStructure ? (
              <button
                type="button"
                className="btn-ghost"
                onClick={() => openLessonById(nextStructure.id)}
              >
                {t("learn.nextLesson")} <Icon name="arrow-right" />
              </button>
            ) : null}
          </div>
        </section>
      </section>
    );
  }

  return (
    <section className="screen stack" aria-label={t("learn.heading")}>
      <div className="page-head">
        <h1 className="screen-heading">{t("learn.heading")}</h1>
        <p className="muted">{t("learn.intro")}</p>
      </div>

      <div className="panel stack">
        <p>
          <strong>
            {t("learn.progressText", { done: doneCount, total: LESSON_STRUCTURE.length })}
          </strong>
        </p>
        <div
          className="learn-progress"
          role="progressbar"
          aria-label={t("learn.progressText", { done: doneCount, total: LESSON_STRUCTURE.length })}
          aria-valuemin={0}
          aria-valuemax={LESSON_STRUCTURE.length}
          aria-valuenow={doneCount}
        >
          <span
            style={{
              width: `${LESSON_STRUCTURE.length === 0 ? 0 : (doneCount / LESSON_STRUCTURE.length) * 100}%`,
            }}
          />
        </div>
        <p className="muted small">{t("learn.progressDeviceNote")}</p>
        {doneCount > 0 ? (
          <p>
            <button type="button" className="btn-ghost" onClick={resetProgress}>
              {t("learn.resetProgress")}
            </button>
          </p>
        ) : null}
      </div>

      <section aria-label={t("learn.pathHeading")}>
        <h2>{t("learn.pathHeading")}</h2>
        <ol className="learn-path">
          {LESSON_STRUCTURE.map((entry, index) => {
            const lesson = lessons.find((item) => item.id === entry.id);
            if (!lesson) {
              return null;
            }
            const isDone = doneIds.includes(entry.id);
            return (
              <li key={entry.id} className="panel learn-step">
                <span className="learn-step-number" aria-hidden="true">
                  {isDone ? <Icon name="check" size={18} /> : index + 1}
                </span>
                <div className="learn-step-body">
                  <h3>{lesson.title}</h3>
                  <p className="muted">{lesson.aim}</p>
                  <p className="muted small">
                    {t("learn.lessonNumber", { number: index + 1 })} · {t("learn.minutes")}
                    {isDone ? ` · ${t("learn.done")}` : ""}
                  </p>
                </div>
                <button
                  type="button"
                  className={isDone ? "btn-ghost" : "btn-accent"}
                  onClick={() => openLessonById(entry.id)}
                >
                  <Icon name="book" /> {isDone ? t("learn.reviewLesson") : t("learn.startLesson")}
                </button>
              </li>
            );
          })}
        </ol>
      </section>

      <section aria-label={t("docs.glossaryHeading")} className="panel stack">
        <h2>{t("docs.glossaryHeading")}</h2>
        <p className="muted">{t("docs.glossaryIntro")}</p>
        <GlossaryList />
      </section>
    </section>
  );
}
