import {
  BookOpen,
  Bot,
  BrainCircuit,
  ChartNoAxesCombined,
  Cpu,
  ClipboardCheck,
  FlaskConical,
  Network,
  Newspaper,
  Sigma,
} from "lucide-react";
export function TrackIcon({
  kind,
  size = 20,
}: {
  kind: string;
  size?: number;
}) {
  const Icon =
    kind === "report"
      ? ClipboardCheck
      : kind === "systems"
        ? Cpu
        : kind === "news"
          ? Newspaper
          : kind === "book"
            ? BookOpen
            : kind === "distribution"
              ? Sigma
              : kind === "factors"
                ? ChartNoAxesCombined
                : kind === "lab"
                  ? FlaskConical
                  : kind === "bot"
                    ? Bot
                    : kind === "machine-learning"
                      ? BrainCircuit
                      : Network;
  return <Icon size={size} strokeWidth={1.6} />;
}
export function TrackArt({
  kind,
  large = false,
}: {
  kind: string;
  large?: boolean;
}) {
  const lines = Array.from({ length: 7 }, (_, i) => i);
  return (
    <svg
      className={`track-art ${large ? "large" : ""}`}
      viewBox="0 0 200 120"
      fill="none"
      aria-hidden="true"
    >
      <defs>
        <pattern
          id={`grid-${kind}-${large}`}
          width="20"
          height="20"
          patternUnits="userSpaceOnUse"
        >
          <path
            d="M20 0H0V20"
            stroke="currentColor"
            strokeWidth=".5"
            opacity=".12"
          />
        </pattern>
      </defs>
      <rect width="200" height="120" fill={`url(#grid-${kind}-${large})`} />
      {kind === "report" ? (
        <g stroke="currentColor">
          <rect
            x="48"
            y="13"
            width="105"
            height="96"
            rx="6"
            fill="var(--art-fill)"
          />
          <path d="M63 30h70M63 39h45M65 77V50m0 27h47" opacity=".5" />
          <path d="m68 70 12-11 10 6 14-15" strokeWidth="2" />
          <path d="M63 90h42M63 98h30" opacity=".5" />
          <circle cx="131" cy="85" r="15" fill="var(--art-fill)" />
          <path d="m123 85 5 5 10-11" strokeWidth="2" />
        </g>
      ) : null}
      {kind === "systems" ? (
        <g stroke="currentColor">
          <rect
            x="62"
            y="25"
            width="76"
            height="70"
            rx="8"
            fill="var(--art-fill)"
          />
          <rect x="77" y="39" width="46" height="42" rx="4" />
          {[0, 1, 2, 3].map((i) => (
            <path
              key={i}
              d={`M${77 + i * 15} 15v10m0 70v10M42 ${37 + i * 15}h20m76 0h20`}
            />
          ))}
          <path d="m84 66 9-15 10 13 13-18" strokeWidth="2" />
          <circle cx="30" cy="60" r="4" />
          <circle cx="170" cy="60" r="4" />
        </g>
      ) : null}
      {kind === "news" ? (
        <g stroke="currentColor">
          <rect
            x="22"
            y="23"
            width="72"
            height="74"
            rx="5"
            fill="var(--art-fill)"
          />
          <path
            d="M34 36h48M34 47h28M34 59h48M34 70h48M34 81h30"
            opacity=".6"
          />
          <path d="M105 60h19m-6-6 6 6-6 6" />
          <path d="M135 91V28m0 63h45" opacity=".4" />
          <path d="m138 76 12-18 11 7 16-28" strokeWidth="2" />
          <circle cx="177" cy="37" r="3" fill="var(--art-fill)" />
        </g>
      ) : null}
      {kind === "book" ? (
        <g stroke="currentColor">
          <path
            d="M100 32Q76 16 40 24V91Q74 83 100 101Q126 83 160 91V24Q124 16 100 32Z"
            fill="var(--art-fill)"
          />
          <path d="M100 32V101M34 31V98Q73 89 100 107Q127 89 166 98V31" />
          <path
            d="M51 40Q71 36 88 45M51 51Q71 47 88 56M51 62Q71 58 88 67M51 73Q69 69 80 75M112 45Q129 36 149 40M112 56Q129 47 149 51M112 67Q129 58 149 62M120 75Q133 70 149 73"
            opacity=".5"
          />
        </g>
      ) : null}
      {kind === "distribution" ? (
        <g stroke="currentColor">
          <path d="M20 96H183M35 96V20" opacity=".3" />
          {lines.map((i) => (
            <path
              key={i}
              d={`M25 95 C${65 - i * 3} 95 ${77 - i * 2} ${7 + i * 9} 105 ${7 + i * 9} S${143 + i * 2} 95 183 95`}
              opacity={0.2 + i * 0.1}
            />
          ))}
        </g>
      ) : null}
      {kind === "factors" ? (
        <g stroke="currentColor">
          {lines.slice(0, 5).map((i) => (
            <path
              key={i}
              d={`M32 ${100 - i * 14} 77 ${78 - i * 13} 113 ${90 - i * 17} 168 ${49 - i * 7}`}
              opacity={0.2 + i * 0.16}
            />
          ))}
          <path d="M32 16v86h142" opacity=".25" />
          <circle cx="113" cy="39" r="4" fill="var(--art-fill)" />
          <circle cx="77" cy="39" r="3" fill="var(--art-fill)" />
        </g>
      ) : null}
      {/* "terminal": a console with a prompt and a plotted line — the Python
          course for a reluctant investor. Without a branch of its own that
          course rendered only the grid background, so its card sat blank
          beside twenty-seven illustrated ones. */}
      {kind === "terminal" ? (
        <g stroke="currentColor">
          <rect
            x="40"
            y="22"
            width="120"
            height="78"
            rx="7"
            fill="var(--art-fill)"
          />
          <path d="M40 38h120" opacity=".5" />
          <circle cx="51" cy="30" r="2.5" />
          <circle cx="60" cy="30" r="2.5" />
          <circle cx="69" cy="30" r="2.5" />
          <path d="m52 52 7 6-7 6" strokeWidth="2" />
          <path d="M66 58h22" opacity=".6" />
          <path d="M52 72h34M52 82h20" opacity=".35" />
          <path d="m98 88 14-16 11 9 16-24" strokeWidth="2" />
          <path d="M98 88h50" opacity=".4" />
        </g>
      ) : null}
      {kind === "lab" ? (
        <g stroke="currentColor">
          <path d="M85 17h30M91 17v37l-33 48q-5 10 8 10h68q13 0 8-10l-33-48V17" />
          <path
            d="m76 79 12-5 18 9 17-6 15 24q4 7-6 7H69q-9 0-5-7z"
            fill="var(--art-fill)"
          />
          <circle cx="96" cy="91" r="3" />
          <circle cx="111" cy="99" r="2" />
          <path d="M142 35h28M156 21v28M35 59h18M44 50v18" opacity=".35" />
        </g>
      ) : null}
      {kind === "bot" ? (
        <g stroke="currentColor">
          <rect
            x="65"
            y="38"
            width="70"
            height="49"
            rx="8"
            fill="var(--art-fill)"
          />
          <path d="M100 38V23M87 97h26M52 51v23M148 51v23" />
          <circle cx="100" cy="19" r="4" />
          <circle cx="84" cy="58" r="4" />
          <circle cx="116" cy="58" r="4" />
          <path d="M88 74h24M32 39H18v46h26M165 34h17v57h-17" opacity=".35" />
        </g>
      ) : null}
      {kind === "crypto" ? (
        <g stroke="currentColor">
          <path d="m100 15 48 29v48l-48 28-48-28V44zM100 15v49m48-20-48 20-48-20m48 20v56M52 92l48-28 48 28" />
          <path d="m100 32 31 19v31l-31 18-31-18V51z" fill="var(--art-fill)" />
          <path
            d="m100 41 13 22-13 8-13-8zM87 68l13 18 13-18-13 8z"
            opacity=".65"
          />
        </g>
      ) : null}
      {kind === "machine-learning" ? (
        <g stroke="currentColor">
          <path
            d="M42 32L100 24M42 32L100 60M42 32L100 96M42 60L100 24M42 60L100 60M42 60L100 96M42 88L100 24M42 88L100 60M42 88L100 96M100 24L158 42M100 24L158 78M100 60L158 42M100 60L158 78M100 96L158 42M100 96L158 78"
            opacity=".3"
          />
          {[32, 60, 88].map((y) => (
            <circle
              key={`input-${y}`}
              cx="42"
              cy={y}
              r="7"
              fill="var(--art-fill)"
            />
          ))}
          {[24, 60, 96].map((y) => (
            <circle
              key={`hidden-${y}`}
              cx="100"
              cy={y}
              r="9"
              fill="var(--art-fill)"
            />
          ))}
          {[42, 78].map((y) => (
            <circle
              key={`output-${y}`}
              cx="158"
              cy={y}
              r="7"
              fill="var(--art-fill)"
            />
          ))}
        </g>
      ) : null}
    </svg>
  );
}
