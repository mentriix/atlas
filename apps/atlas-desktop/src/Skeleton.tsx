interface Props {
  className?: string;
  w?: string | number;
  h?: string | number;
  r?: number;
}

export function Skeleton({ className = "", w, h = 14, r = 4 }: Props) {
  return (
    <span
      className={`skel ${className}`}
      style={{ width: w, height: h, borderRadius: r }}
      aria-hidden
    />
  );
}

export function SkeletonLista({ n = 4 }: { n?: number }) {
  return (
    <div className="skel-list" data-testid="skeleton-setups">
      {Array.from({ length: n }).map((_, i) => (
        <div className="setup-card skel-card" key={i}>
          <div className="skel-line">
            <Skeleton className="skel-head" w={120} h={20} />
            <Skeleton w={30} h={20} />
          </div>
          <div className="skel-line">
            <Skeleton w={68} h={16} />
            <Skeleton w={56} h={16} />
          </div>
          <div className="skel-metrics">
            <Skeleton h={38} r={4} />
            <Skeleton h={38} r={4} />
            <Skeleton h={38} r={4} />
            <Skeleton h={38} r={4} />
          </div>
          <Skeleton w="58%" h={12} />
        </div>
      ))}
    </div>
  );
}

const CANDLES = [
  [28, 16], [24, 20], [30, 14], [22, 22], [26, 18], [20, 20],
  [24, 16], [18, 22], [22, 18], [16, 20], [20, 16], [14, 22],
  [18, 18], [22, 20], [26, 16], [30, 22], [34, 18], [38, 20],
  [42, 16], [46, 22], [50, 18], [54, 20], [58, 16], [62, 18],
];

export function SkeletonGrafico() {
  return (
    <div className="skel-chart" data-testid="skeleton-chart">
      <div className="skel-line chart-bar">
        <Skeleton className="skel-head" w={148} h={28} />
        <Skeleton w={72} h={12} />
      </div>
      <div className="skel-paso1">
        {Array.from({ length: 3 }).map((_, i) => (
          <div className="skel-factor" key={i}>
            <Skeleton w={64} h={10} />
            <Skeleton className="skel-head" w={72} h={14} />
          </div>
        ))}
      </div>
      <div className="skel-levels">
        {Array.from({ length: 4 }).map((_, i) => (
          <div className="skel-level-cell" key={i}>
            <Skeleton w={56} h={10} />
            <Skeleton className="skel-head" w={88} h={20} />
          </div>
        ))}
      </div>
      <div className="skel-line" style={{ justifyContent: "flex-start" }}>
        <Skeleton w={72} h={36} r={10} />
        <Skeleton w={128} h={36} r={10} />
        <Skeleton w={112} h={36} r={10} />
      </div>
      <div className="skel-plot" aria-hidden>
        <span className="skel-band oferta" />
        <span className="skel-band demanda secundaria" />
        <span className="skel-band demanda setup" />
        <span className="skel-candles">
          {CANDLES.map(([top, height], i) => (
            <span
              className="skel-candle"
              key={i}
              style={{ left: `${(i / CANDLES.length) * 100}%`, top: `${top}%`, height: `${height}%` }}
            />
          ))}
        </span>
        <span className="skel-gutter" />
        <span className="skel-gutter-tag tp" />
        <span className="skel-gutter-tag entrada" />
        <span className="skel-gutter-tag sl" />
        <span className="skel-axis">
          <Skeleton w={28} h={8} r={2} />
          <Skeleton w={28} h={8} r={2} />
          <Skeleton w={28} h={8} r={2} />
          <Skeleton w={28} h={8} r={2} />
          <Skeleton w={28} h={8} r={2} />
        </span>
        <span className="skel-time">
          <Skeleton w={36} h={8} r={2} />
          <Skeleton w={36} h={8} r={2} />
          <Skeleton w={36} h={8} r={2} />
          <Skeleton w={36} h={8} r={2} />
        </span>
      </div>
    </div>
  );
}

export function SkeletonTabla({ rows = 20 }: { rows?: number }) {
  return (
    <div className="skel-table" data-testid="skeleton-table">
      {Array.from({ length: rows }).map((_, i) => (
        <div className="skel-tile" key={i}>
          <div className="skel-line">
            <Skeleton className="skel-head" w="48%" h={18} />
            <Skeleton w={64} h={18} />
          </div>
          <div className="skel-line">
            <Skeleton w="28%" h={12} />
            <Skeleton w="22%" h={12} />
            <Skeleton w={28} h={16} />
          </div>
          <div className="skel-line">
            <Skeleton w="26%" h={22} />
            <Skeleton w="26%" h={22} />
            <Skeleton w="26%" h={22} />
          </div>
        </div>
      ))}
    </div>
  );
}

export function SkeletonSesgos({ rows = 8 }: { rows?: number }) {
  return (
    <div className="skel-sesgos" data-testid="skeleton-sesgos">
      <div className="bias-board-head" aria-hidden>
        <Skeleton w={56} h={10} />
        <Skeleton w={36} h={10} />
        <Skeleton w={88} h={10} />
        <Skeleton w={72} h={10} />
        <Skeleton w={44} h={10} />
      </div>
      {Array.from({ length: rows }).map((_, i) => (
        <div className="bias-board-row skel-bias" key={i}>
          <div className="bias-id">
            <Skeleton className="skel-head" w={140} h={18} />
            <Skeleton w={64} h={12} />
          </div>
          <Skeleton h={16} r={3} />
          <Skeleton h={16} r={3} />
          <Skeleton h={16} r={3} />
          <Skeleton w={72} h={22} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonKpis() {
  return (
    <div className="kpi-row">
      <Skeleton h={86} r={16} />
      <Skeleton h={86} r={16} />
      <Skeleton h={86} r={16} />
    </div>
  );
}
