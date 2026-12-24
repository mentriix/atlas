interface Props {
  className?: string;
  w?: string | number;
  h?: string | number;
  r?: number;
}

export function Skeleton({ className = "", w, h = 14, r = 8 }: Props) {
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
            <Skeleton className="skel-head" w={128} h={18} />
            <Skeleton w={28} h={16} />
          </div>
          <div className="skel-line">
            <Skeleton w={72} h={14} />
            <Skeleton w={56} h={14} />
          </div>
          <div className="skel-metrics">
            <Skeleton h={32} r={6} />
            <Skeleton h={32} r={6} />
            <Skeleton h={32} r={6} />
            <Skeleton h={32} r={6} />
          </div>
          <Skeleton w="68%" h={12} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonGrafico() {
  return (
    <div className="skel-chart" data-testid="skeleton-chart">
      <div className="skel-line chart-bar">
        <Skeleton className="skel-head" w={160} h={28} />
        <Skeleton w={72} h={12} />
      </div>
      <div className="skel-levels">
        <Skeleton h={75} r={0} />
        <Skeleton h={75} r={0} />
        <Skeleton h={75} r={0} />
        <Skeleton h={75} r={0} />
      </div>
      <div className="skel-line" style={{ justifyContent: "flex-end" }}>
        <Skeleton w={72} h={34} r={8} />
        <Skeleton w={128} h={34} r={8} />
        <Skeleton w={112} h={34} r={8} />
      </div>
      <div className="skel-plot" aria-hidden>
        <span className="skel-zone oferta" />
        <span className="skel-zone demanda" />
        {[42, 58, 36, 70, 48, 82, 64, 90, 54, 76, 44, 68, 38, 60, 50, 74, 46, 62].map((h, i) => (
          <span className="skel-candle" key={i} style={{ height: `${h}%` }} />
        ))}
        <span className="skel-axis">
          <Skeleton w={32} h={8} r={3} />
          <Skeleton w={32} h={8} r={3} />
          <Skeleton w={32} h={8} r={3} />
          <Skeleton w={32} h={8} r={3} />
          <Skeleton w={32} h={8} r={3} />
        </span>
      </div>
      <Skeleton className="skel-paso1" w="100%" h={53.39} r={8} />
    </div>
  );
}

export function SkeletonTabla({ rows = 8 }: { rows?: number }) {
  return (
    <div className="skel-table" data-testid="skeleton-table">
      {Array.from({ length: rows }).map((_, i) => (
        <div className="skel-tile instrument-tile" key={i}>
          <div className="skel-line">
            <Skeleton className="skel-head" w="42%" h={16} />
            <Skeleton w={64} h={18} />
          </div>
          <Skeleton w="36%" h={12} />
          <Skeleton w="58%" h={12} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonKpis() {
  return (
    <div className="kpi-row">
      <Skeleton h={86} r={14} />
      <Skeleton h={86} r={14} />
      <Skeleton h={86} r={14} />
    </div>
  );
}
