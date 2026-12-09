import { useTranslation } from "react-i18next";
import type { ChartSeries } from "../../api/apiClient";

// Plain-SVG trend chart from M6's chart_series (FR-10). No charting library
// (ADR-0012 OPEN). A period with a null value is a gap: the line breaks and
// no point is drawn there — never an interpolated point. Values are shown
// exactly as the API returned them; parsing is only for point positions.
const WIDTH = 560;
const HEIGHT = 200;
const PAD_LEFT = 56;
const PAD_RIGHT = 16;
const PAD_TOP = 20;
const PAD_BOTTOM = 28;

function numericValue(raw: string | null | undefined): number | null {
  if (raw === null || raw === undefined) {
    return null;
  }
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : null;
}

export function TrendChart({ series }: { series: ChartSeries }) {
  const { t } = useTranslation();
  const periods = series.periods ?? [];
  const values = series.values ?? [];
  const points = periods.map((period, index) => ({
    period,
    raw: values[index] ?? null,
    value: numericValue(values[index]),
  }));
  const numeric = points.filter((p) => p.value !== null).map((p) => p.value as number);

  if (points.length === 0 || numeric.length === 0) {
    return <p>{t("analysis.notAvailable")}</p>;
  }

  const min = Math.min(...numeric);
  const max = Math.max(...numeric);
  const span = max - min;
  const xFor = (index: number) =>
    PAD_LEFT + (index * (WIDTH - PAD_LEFT - PAD_RIGHT)) / Math.max(points.length - 1, 1);
  const yFor = (value: number) =>
    span === 0 ? HEIGHT / 2 : PAD_TOP + ((max - value) / span) * (HEIGHT - PAD_TOP - PAD_BOTTOM);
  const minPoint = points.find((p) => p.value === min);
  const maxPoint = points.find((p) => p.value === max);
  // Text alternative for the chart: one sentence listing every period/value
  // pair, so the values are available without the picture.
  const dataId = `trend-data-${series.metric_id}`;
  const dataText = `${series.name}: ${points
    .map((p) => `${p.period}: ${p.raw ?? t("analysis.notAvailable")}`)
    .join("; ")}.`;

  // Runs of consecutive points with a value; each run is one polyline.
  const runs: { index: number; value: number }[][] = [];
  let run: { index: number; value: number }[] = [];
  for (const [index, point] of points.entries()) {
    if (point.value === null) {
      if (run.length > 0) {
        runs.push(run);
        run = [];
      }
      continue;
    }
    run.push({ index, value: point.value });
  }
  if (run.length > 0) {
    runs.push(run);
  }

  return (
    <>
      <svg
        role="img"
        aria-label={series.name}
        aria-describedby={dataId}
        width="100%"
        style={{ height: "auto", maxWidth: WIDTH }}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      >
        <line
          x1={PAD_LEFT}
          y1={PAD_TOP}
          x2={PAD_LEFT}
          y2={HEIGHT - PAD_BOTTOM}
          stroke="#767676"
          strokeWidth={1}
        />
        {maxPoint?.raw ? (
          <text x={PAD_LEFT - 6} y={yFor(max) + 4} textAnchor="end" fontSize={13}>
            {maxPoint.raw}
          </text>
        ) : null}
        {span > 0 && minPoint?.raw ? (
          <text x={PAD_LEFT - 6} y={yFor(min) + 4} textAnchor="end" fontSize={13}>
            {minPoint.raw}
          </text>
        ) : null}
        {runs
          .filter((segment) => segment.length > 1)
          .map((segment) => (
            <polyline
              key={`line-${segment[0]?.index}`}
              points={segment.map((p) => `${xFor(p.index)},${yFor(p.value)}`).join(" ")}
              fill="none"
              stroke="#005fcc"
              strokeWidth={2}
            />
          ))}
        {points.map((point, index) =>
          point.value === null ? null : (
            <g key={`point-${point.period}`}>
              {numeric.length === 1 ? (
                <circle
                  cx={xFor(index)}
                  cy={yFor(point.value)}
                  r={8}
                  fill="none"
                  stroke="#005fcc"
                  strokeWidth={2}
                />
              ) : null}
              <circle cx={xFor(index)} cy={yFor(point.value)} r={4} fill="#005fcc" />
              <text x={xFor(index)} y={yFor(point.value) - 10} textAnchor="middle" fontSize={13}>
                {point.raw}
              </text>
            </g>
          ),
        )}
        {points.map((point, index) => (
          <text
            key={`period-${point.period}`}
            x={xFor(index)}
            y={HEIGHT - 8}
            textAnchor="middle"
            fontSize={13}
          >
            {point.period}
          </text>
        ))}
      </svg>
      <p id={dataId} className="visually-hidden">
        {dataText}
      </p>
    </>
  );
}
