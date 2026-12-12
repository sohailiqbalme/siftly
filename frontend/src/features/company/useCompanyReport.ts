import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ApiError,
  explainCompany,
  getCompany,
  getFilingEvents,
  getFigureEvidence,
  getLatestPriceInfo,
  getPeers,
  saveAnalysis,
} from "../../api/client";
import type { CompanyExplanation, LatestPriceInfo } from "../../api/client";
import type { CompanyDetail, FigureEvidence, FilingEventCheck, PeerMetric } from "../../api/types";

/** OBS-001 filing-event tile state: loading, loaded check and error
 * are three distinct states; an error never reads as "none found". */
export type FilingEventsState =
  { kind: "loading" } | { kind: "loaded"; check: FilingEventCheck } | { kind: "error" };

export type PriceState =
  { kind: "loading" } | { kind: "loaded"; info: LatestPriceInfo | null } | { kind: "error" };

export interface EvidenceModalState {
  title: string;
  loading: boolean;
  evidence: FigureEvidence;
  /** Internal reference (metric/rule code) — shown only inside the
   * evidence receipt, labelled as a reference. */
  reference?: string;
}

export type OpenFigureEvidence = (
  figureId: string,
  title: string,
  fallback: FigureEvidence,
  reference?: string,
) => void;

/**
 * Company report data: loads the report and peers, the price-data
 * labelling, the on-demand plain-words explanation, saving, retry and
 * the evidence receipt. Rendering lives in the section components.
 */
export function useCompanyReport(ticker: string) {
  const { t, i18n } = useTranslation();
  const [detail, setDetail] = useState<CompanyDetail | null>(null);
  // Price-data labelling state machine: loading, loaded (info or null
  // for no stored bar) and error are three distinct states — an error
  // is never silently shown as "no data", and loading never as either.
  const [priceState, setPriceState] = useState<
    { kind: "loading" } | { kind: "loaded"; info: LatestPriceInfo | null } | { kind: "error" }
  >({ kind: "loading" });
  const [explanation, setExplanation] = useState<CompanyExplanation | null>(null);
  const [explainState, setExplainState] = useState<"idle" | "loading" | "error">("idle");
  const [peers, setPeers] = useState<PeerMetric[]>([]);
  const [filingEventsState, setFilingEventsState] = useState<FilingEventsState>({
    kind: "loading",
  });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<{ message: string; requestId: string } | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);
  // The evidence modal (Mac, acef153): the modal itself is declared once
  // here, not inside the load effect, so it survives the review's single
  // merged effect above.
  const [evidenceModal, setEvidenceModal] = useState<{
    title: string;
    loading: boolean;
    evidence: FigureEvidence;
    /** Internal reference (metric/rule code) — shown only inside this
     * evidence receipt, labelled as a reference. */
    reference?: string;
  } | null>(null);
  useEffect(() => {
    // Reset the report state when the ticker (or reload) changes, so the
    // previous company's figures never linger under the new ticker. The
    // reset is synchronous state for the incoming load, not an external
    // subscription, so the effect-setState rule is disabled for these lines.
    /* eslint-disable react-hooks/set-state-in-effect */
    setDetail(null);
    setPriceState({ kind: "loading" });
    setFilingEventsState({ kind: "loading" });
    setExplanation(null);
    setExplainState("idle");
    setPeers([]);
    setLoadError(null);
    setLoading(true);
    /* eslint-enable react-hooks/set-state-in-effect */
    void (async () => {
      try {
        const loadedDetail = await getCompany(ticker);
        let loadedPeers: PeerMetric[] = [];
        try {
          loadedPeers = await getPeers(ticker);
        } catch {
          // If the backend has fewer than 3 sector peers or no comparison yet,
          // keep the rest of the SEC EDGAR report intact instead of failing.
          loadedPeers = [];
        }
        setDetail(loadedDetail);
        setPeers(loadedPeers);
      } catch (err) {
        if (err instanceof ApiError) {
          setLoadError({
            message: err.displayMessage(t, i18n.language),
            requestId: err.requestId !== "-" ? err.requestId : "",
          });
        } else {
          setLoadError({ message: t("apiErrors.not_available"), requestId: "" });
        }
        setDetail(null);
        setPeers([]);
      } finally {
        setLoading(false);
      }
    })();
    // t and i18n.language are stable for the load; reloadNonce re-runs it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ticker, reloadNonce]);

  // Price-data labelling, fetched once the company id is known. The
  // raw close is never fetched into the UI or displayed; only as-of
  // date, provider, currency and staleness label the calculated
  // figures. No stored bar (null) shows the Not available price note,
  // a failure shows the distinct price-error note — fail closed,
  // never a guessed price, and a price failure never breaks the rest
  // of the report.
  const companyId = detail?.companyId;
  useEffect(() => {
    if (!companyId) return;
    let active = true;
    void (async () => {
      try {
        const info = await getLatestPriceInfo(companyId);
        if (active) setPriceState({ kind: "loaded", info });
      } catch {
        if (active) setPriceState({ kind: "error" });
      }
    })();
    return () => {
      active = false;
    };
  }, [companyId, reloadNonce]);

  // OBS-001 filing-event evidence, fetched once the company id is
  // known. A failure shows the tile's distinct error state and never
  // breaks the rest of the report or reads as "none found".
  useEffect(() => {
    if (!companyId) return;
    let active = true;
    void (async () => {
      try {
        const check = await getFilingEvents(companyId);
        if (active) setFilingEventsState({ kind: "loaded", check });
      } catch {
        if (active) setFilingEventsState({ kind: "error" });
      }
    })();
    return () => {
      active = false;
    };
  }, [companyId, reloadNonce]);

  // Plain-words explanation: explicit user action only, never on
  // mount (D79). The deterministic summary lines above stay as they
  // are; this adds the model-written (or fallback) explanation below.
  const handleExplain = () => {
    if (!detail?.companyId || explainState === "loading") return;
    setExplainState("loading");
    void (async () => {
      try {
        const loaded = await explainCompany(detail.companyId!);
        setExplanation(loaded);
        setExplainState("idle");
      } catch {
        setExplainState("error");
      }
    })();
  };

  const handleRetry = () => {
    setLoading(true);
    setLoadError(null);
    setReloadNonce((nonce) => nonce + 1);
  };

  const handleSave = () => {
    setSaveError(null);
    void (async () => {
      try {
        await saveAnalysis();
      } catch (err) {
        // No saved-list endpoint exists yet (D67): name that inline
        // instead of a generic failure.
        if (err instanceof ApiError && err.code === "not_available") {
          setSaveError(t("notAvailable.saved"));
        } else if (err instanceof ApiError) {
          setSaveError(err.displayMessage(t, i18n.language));
        } else {
          setSaveError(t("notAvailable.saved"));
        }
      }
    })();
  };
  const openFigureEvidence = (
    figureId: string,
    title: string,
    fallback: FigureEvidence,
    reference?: string,
  ) => {
    setEvidenceModal({
      title,
      loading: Boolean(detail?.companyId && detail?.reportId),
      evidence: fallback,
      reference,
    });
    if (detail?.companyId && detail?.reportId) {
      void (async () => {
        try {
          const fresh = await getFigureEvidence(detail.companyId!, detail.reportId!, figureId);
          setEvidenceModal((prev) =>
            prev && prev.title === title
              ? { title, loading: false, evidence: fresh, reference: prev.reference }
              : prev,
          );
        } catch {
          setEvidenceModal((prev) => (prev ? { ...prev, loading: false } : prev));
        }
      })();
    }
  };
  return {
    detail,
    priceState,
    filingEventsState,
    explanation,
    explainState,
    peers,
    loading,
    loadError,
    saveError,
    evidenceModal,
    setEvidenceModal,
    handleExplain,
    handleRetry,
    handleSave,
    openFigureEvidence,
  };
}
