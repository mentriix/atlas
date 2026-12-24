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
  { top: 38, body: 14, wick: 26, up: false },
  { top: 28, body: 18, wick: 30, up: true },
  { top: 34, body: 11, wick: 22, up: false },
  { top: 22, body: 16, wick: 28, up: true },
  { top: 30, body: 20, wick: 32, up: false },
  { top: 18, body: 12, wick: 24, up: true },
  { top: 26, body: 15, wick: 27, up: false },
  { top: 36, body: 19, wick: 31, up: false },
  { top: 24, body: 10, wick: 21, up: true },
  { top: 32, body: 17, wick: 29, up: false },
  { top: 20, body: 13, wick: 25, up: true },
  { top: 29, body: 18, wick: 30, up: false },
  { top: 16, body: 11, wick: 23, up: true },
  { top: 27, body: 16, wick: 28, up: false },
  { top: 35, body: 14, wick: 26, up: false },
  { top: 42, body: 20, wick: 33, up: false },
  { top: 31, body: 12, wick: 24, up: true },
  { top: 39, body: 17, wick: 29, up: false },
  { top: 25, body: 15, wick: 27, up: true },
  { top: 33, body: 19, wick: 31, up: false },
  { top: 44, body: 13, wick: 25, up: false },
  { top: 37, body: 10, wick: 22, up: true },
  { top: 46, body: 16, wick: 28, up: false },
  { top: 40, body: 12, wick: 24, up: true },
];

export function SkeletonGrafico() {
  return (
    <div className="skel-chart" data-testid="skeleton-chart">
      <div className="skel-line chart-head">
        <Skeleton className="skel-head" w={148} h={28} />
        <Skeleton w={220} h={14} />
      </div>
      <div className="skel-plan">
        <div className="skel-levels">
          {Array.from({ length: 4 }).map((_, i) => (
            <div className="skel-level-cell" key={i}>
              <Skeleton w={56} h={10} />
              <Skeleton className="skel-head" w={108} h={26} />
            </div>
          ))}
        </div>
        <div className="skel-line" style={{ justifyContent: "flex-start" }}>
          <Skeleton w={72} h={36} r={10} />
          <Skeleton w={128} h={36} r={10} />
          <Skeleton w={112} h={36} r={10} />
        </div>
      </div>
      <div className="skel-plot" aria-hidden>
        <span className="skel-band oferta" />
        <span className="skel-band demanda secundaria" />
        <span className="skel-band demanda setup" />
        <span className="skel-candles">
          {CANDLES.map((c, i) => (
            <span
              className={`skel-candle ${c.up ? "up" : "down"}`}
              key={i}
              style={{ left: `${(i / CANDLES.length) * 100}%`, top: `${c.top}%`, height: `${c.wick}%` }}
            >
              <i style={{ height: `${(c.body / c.wick) * 100}%` }} />
            </span>
          ))}
        </span>
        <span className="skel-tag tp" />
        <span className="skel-tag entrada" />
        <span className="skel-tag sl" />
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

export function SkeletonTabla({ rows = 16 }: { rows?: number }) {
  return (
    <div className="skel-sesgos" data-testid="skeleton-table">
      <div className="bias-board-head activos-head" aria-hidden>
        <Skeleton w={56} h={10} />
        <Skeleton w={48} h={10} />
        <Skeleton w={36} h={10} />
        <Skeleton w={88} h={10} />
        <Skeleton w={72} h={10} />
        <Skeleton w={44} h={10} />
      </div>
      {Array.from({ length: rows }).map((_, i) => (
        <div className="bias-board-row activos-row skel-bias" key={i}>
          <div className="bias-id">
            <Skeleton className="skel-head" w={140} h={16} />
            <Skeleton w={64} h={12} />
          </div>
          <Skeleton w={72} h={12} />
          <Skeleton h={14} r={3} />
          <Skeleton h={14} r={3} />
          <Skeleton h={14} r={3} />
          <Skeleton w={72} h={20} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonSesgos({ rows = 12 }: { rows?: number }) {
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
            <Skeleton className="skel-head" w={140} h={16} />
            <Skeleton w={64} h={12} />
          </div>
          <Skeleton h={14} r={3} />
          <Skeleton h={14} r={3} />
          <Skeleton h={14} r={3} />
          <Skeleton w={72} h={20} />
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
