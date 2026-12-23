interface Props {
  className?: string;
  w?: string | number;
  h?: string | number;
  r?: number;
}

export function Skeleton({ className = "", w, h = 12, r = 10 }: Props) {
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
          <div className="setup-card-top">
            <Skeleton className="skel-head" w={88} h={16} />
            <Skeleton w={36} h={18} r={999} />
          </div>
          <Skeleton w="62%" h={12} />
          <Skeleton w={72} h={18} r={999} />
          <div className="metrics">
            <Skeleton h={36} r={10} />
            <Skeleton h={36} r={10} />
            <Skeleton h={36} r={10} />
            <Skeleton h={36} r={10} />
          </div>
          <Skeleton w="80%" h={11} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonGrafico() {
  return (
    <div className="skel-chart" data-testid="skeleton-chart">
      <div className="chart-bar">
        <Skeleton className="skel-head" w={140} h={18} />
        <Skeleton w={88} h={32} r={999} />
        <Skeleton w={120} h={32} r={999} />
        <Skeleton w={110} h={32} r={999} />
      </div>
      <div className="skel-metrics">
        <Skeleton h={42} r={10} />
        <Skeleton h={42} r={10} />
        <Skeleton h={42} r={10} />
        <Skeleton h={42} r={10} />
      </div>
      <Skeleton className="skel-plot" h="100%" r={16} />
      <div className="paso1-grid">
        <Skeleton h={72} r={14} />
        <Skeleton h={72} r={14} />
        <Skeleton h={72} r={14} />
      </div>
    </div>
  );
}

export function SkeletonTabla({ rows = 8 }: { rows?: number }) {
  return (
    <div className="skel-table" data-testid="skeleton-table">
      {Array.from({ length: rows }).map((_, i) => (
        <div className="skel-row" key={i}>
          <Skeleton w={48} h={18} r={999} />
          <Skeleton className="skel-head" w="28%" h={14} />
          <Skeleton w={72} h={18} r={999} />
          <Skeleton w="22%" h={14} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonKpis() {
  return (
    <div className="kpi-row">
      <Skeleton h={88} r={16} />
      <Skeleton h={88} r={16} />
      <Skeleton h={88} r={16} />
    </div>
  );
}
