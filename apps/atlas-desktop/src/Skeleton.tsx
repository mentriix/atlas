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
            <Skeleton className="skel-head" w={112} h={18} />
            <Skeleton w={28} h={18} />
          </div>
          <div className="skel-line">
            <Skeleton w={64} h={14} />
            <Skeleton w={52} h={14} />
          </div>
          <div className="skel-metrics">
            <Skeleton h={28} r={3} />
            <Skeleton h={28} r={3} />
            <Skeleton h={28} r={3} />
            <Skeleton h={28} r={3} />
          </div>
          <Skeleton w="62%" h={10} />
        </div>
      ))}
    </div>
  );
}

const CANDLES = [
  [46, 12], [40, 16], [44, 14], [36, 18], [42, 12], [34, 16],
  [38, 14], [30, 18], [34, 12], [28, 16], [32, 14], [26, 18],
  [30, 12], [24, 16], [28, 14], [22, 18], [26, 12], [32, 16],
  [36, 14], [30, 18], [34, 12], [40, 16], [36, 14], [42, 12],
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
            <Skeleton className="skel-head" w={88} h={22} />
          </div>
        ))}
      </div>
      <div className="skel-line" style={{ justifyContent: "flex-end" }}>
        <Skeleton w={72} h={32} r={4} />
        <Skeleton w={128} h={32} r={4} />
        <Skeleton w={112} h={32} r={4} />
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
            <Skeleton w="36%" h={12} />
            <Skeleton w="28%" h={12} />
            <Skeleton w={28} h={12} />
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
            <Skeleton className="skel-head" w={120} h={18} />
            <Skeleton w={64} h={12} />
          </div>
          <Skeleton h={18} r={3} />
          <Skeleton h={18} r={3} />
          <Skeleton h={18} r={3} />
          <Skeleton w={72} h={22} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonKpis() {
  return (
    <div className="kpi-row">
      <Skeleton h={78} r={8} />
      <Skeleton h={78} r={8} />
      <Skeleton h={78} r={8} />
    </div>
  );
}
