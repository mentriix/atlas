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
            <Skeleton h={36} r={8} />
            <Skeleton h={36} r={8} />
            <Skeleton h={36} r={8} />
            <Skeleton h={36} r={8} />
          </div>
          <Skeleton w="68%" h={13} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonGrafico() {
  return (
    <div className="skel-chart" data-testid="skeleton-chart">
      <div className="skel-line">
        <Skeleton className="skel-head" w={160} h={28} />
      </div>
      <div className="skel-metrics">
        <Skeleton h={68} r={12} />
        <Skeleton h={68} r={12} />
        <Skeleton h={68} r={12} />
        <Skeleton h={68} r={12} />
      </div>
      <div className="skel-line" style={{ justifyContent: "flex-end" }}>
        <Skeleton w={72} h={36} r={11} />
        <Skeleton w={128} h={36} r={11} />
        <Skeleton w={112} h={36} r={11} />
      </div>
      <Skeleton className="skel-plot" h="100%" r={14} />
      <div className="paso1-grid">
        <Skeleton h={42} r={8} />
        <Skeleton h={42} r={8} />
        <Skeleton h={42} r={8} />
      </div>
    </div>
  );
}

export function SkeletonTabla({ rows = 8 }: { rows?: number }) {
  return (
    <div className="skel-table" data-testid="skeleton-table">
      {Array.from({ length: rows }).map((_, i) => (
        <div className="skel-row" key={i}>
          <Skeleton w={72} h={14} />
          <Skeleton className="skel-head" w="28%" h={16} />
          <Skeleton w={64} h={14} />
          <Skeleton w="22%" h={14} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonKpis() {
  return (
    <div className="island kpi-row">
      <Skeleton h={64} r={12} />
      <Skeleton h={64} r={12} />
      <Skeleton h={64} r={12} />
    </div>
  );
}
