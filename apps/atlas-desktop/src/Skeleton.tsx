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
            <Skeleton className="skel-head" w={120} h={18} />
            <Skeleton w={72} h={22} r={999} />
            <Skeleton w={64} h={22} r={999} />
            <Skeleton w={42} h={22} r={999} />
          </div>
          <div className="skel-metrics">
            <Skeleton h={48} r={10} />
            <Skeleton h={48} r={10} />
            <Skeleton h={48} r={10} />
            <Skeleton h={48} r={10} />
          </div>
          <Skeleton w="70%" h={14} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonGrafico() {
  return (
    <div className="skel-chart" data-testid="skeleton-chart">
      <div className="skel-line">
        <Skeleton className="skel-head" w={180} h={22} />
        <Skeleton w={92} h={36} r={999} />
        <Skeleton w={128} h={36} r={999} />
        <Skeleton w={112} h={36} r={999} />
      </div>
      <div className="skel-metrics">
        <Skeleton h={64} r={12} />
        <Skeleton h={64} r={12} />
        <Skeleton h={64} r={12} />
        <Skeleton h={64} r={12} />
      </div>
      <Skeleton className="skel-plot" h="100%" r={16} />
      <div className="paso1-grid">
        <Skeleton h={78} r={14} />
        <Skeleton h={78} r={14} />
        <Skeleton h={78} r={14} />
      </div>
    </div>
  );
}

export function SkeletonTabla({ rows = 8 }: { rows?: number }) {
  return (
    <div className="skel-table" data-testid="skeleton-table">
      {Array.from({ length: rows }).map((_, i) => (
        <div className="skel-row" key={i}>
          <Skeleton w={56} h={20} r={999} />
          <Skeleton className="skel-head" w="30%" h={16} />
          <Skeleton w={84} h={20} r={999} />
          <Skeleton w="24%" h={16} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonKpis() {
  return (
    <div className="kpi-row">
      <Skeleton h={96} r={16} />
      <Skeleton h={96} r={16} />
      <Skeleton h={96} r={16} />
    </div>
  );
}
