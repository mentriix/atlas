interface Props {
  className?: string;
  w?: string | number;
  h?: string | number;
  strong?: boolean;
}

export function Skeleton({ className = "", w, h = 12, strong = false }: Props) {
  return (
    <span
      className={`skel ${strong ? "skel-strong" : ""} ${className}`.trim()}
      style={{ width: w, height: h }}
      aria-hidden
    />
  );
}

export function SkeletonLista({ n = 9 }: { n?: number }) {
  return (
    <div className="skel-list" data-testid="skeleton-setups">
      {Array.from({ length: n }).map((_, i) => (
        <div className={`skel-row ${i === 0 ? "is-selected" : ""}`} key={i}>
          <div className="skel-row-top">
            <Skeleton strong w={128} h={15} />
            <div className="skel-row-top">
              <Skeleton w={52} h={12} />
              <Skeleton w={44} h={12} />
              <Skeleton w={28} h={20} />
            </div>
          </div>
          <div className="setup-prices skel-row-prices">
            <span><Skeleton w={64} h={13} /></span>
            <span><Skeleton w={64} h={13} /></span>
            <span><Skeleton w={64} h={13} /></span>
            <span><Skeleton w={40} h={13} /></span>
          </div>
          {i === 0 ? <Skeleton w={168} h={10} /> : null}
        </div>
      ))}
    </div>
  );
}

const CANDLES = Array.from({ length: 52 }, (_, i) => {
  const wave = Math.sin(i / 4.8) * 16 + Math.sin(i / 10.2) * 10 + Math.cos(i / 3.4) * 5;
  const drift = 28 + i * 0.42;
  const mid = Math.max(18, Math.min(76, drift + wave));
  const body = 18 + (i % 5) * 6;
  const wick = body + 14 + (i % 4) * 4;
  const width = 7;
  return { mid, body, wick, width };
});

export function SkeletonGrafico() {
  return (
    <div className="skel-chart" data-testid="skeleton-chart">
      <div className="chart-head">
        <Skeleton strong w={148} h={18} />
        <Skeleton w={220} h={12} />
      </div>
      <div className="trade-plan">
        {Array.from({ length: 4 }).map((_, i) => (
          <div className="trade-cell" key={i}>
            <Skeleton w={56} h={11} />
            <Skeleton strong w={96} h={20} />
          </div>
        ))}
      </div>
      <div className="chart-toolbar">
        <div className="skel-tf tf-bar">
          {Array.from({ length: 9 }).map((_, i) => (
            <Skeleton key={i} w={34} h={24} />
          ))}
        </div>
        <div className="chart-filters">
          <Skeleton w={108} h={30} />
          <Skeleton w={92} h={30} />
        </div>
      </div>
      <div className="skel-plot" aria-hidden>
        <span className="skel-band" style={{ top: "14%" }}><i className="skel-band-base" /></span>
        <span className="skel-band" style={{ top: "38%" }}><i className="skel-band-base" /></span>
        <span className="skel-band" style={{ top: "78%" }}><i className="skel-band-base" /></span>
        <div className="skel-candles">
          {CANDLES.map((c, i) => (
            <span className="skel-candle" key={i} style={{ width: c.width }}>
              <span
                className="skel-wick"
                style={{ height: `${c.wick}px`, bottom: `calc(${c.mid}% - ${Math.round(c.wick / 2)}px)` }}
              />
              <span
                className="skel-body"
                style={{
                  height: `${c.body}px`,
                  width: `${c.width}px`,
                  bottom: `calc(${c.mid}% - ${Math.round(c.body / 2)}px)`,
                }}
              />
            </span>
          ))}
        </div>
        <span className="skel-axis">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} w={28} h={10} />
          ))}
        </span>
        <span className="skel-time">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} w={36} h={10} />
          ))}
        </span>
      </div>
    </div>
  );
}

export function SkeletonTabla({ rows = 12, cols = 5 }: { rows?: number; cols?: number }) {
  const grid = cols === 6 ? "activos-grid" : "sesgos-grid";
  return (
    <div className="skel-table" data-testid="skeleton-table">
      <div className={`data-head ${grid}`} aria-hidden>
        {Array.from({ length: cols }).map((_, i) => (
          <Skeleton key={i} w={i === 0 ? 56 : 48} h={11} />
        ))}
      </div>
      {Array.from({ length: rows }).map((_, i) => (
        <div className={`data-row ${grid}`} key={i}>
          <div className="asset-cell">
            <span className="asset-rail bias-bar" />
            <Skeleton strong w={120} h={13} />
            <Skeleton w={56} h={12} />
          </div>
          {Array.from({ length: cols - 1 }).map((__, j) => (
            <Skeleton key={j} w={j === cols - 2 ? 72 : 64} h={13} />
          ))}
        </div>
      ))}
    </div>
  );
}
