interface Option {
  id: string;
  label: string;
}

interface Props {
  value: string;
  options: Option[];
  onChange: (id: string) => void;
  testid?: string;
}

export default function Segmented({ value, options, onChange, testid }: Props) {
  return (
    <div className="seg tf-bar" role="tablist" data-testid={testid}>
      {options.map((o) => (
        <span key={o.id} className="seg-slot">
          {o.id === "4H" ? <span className="seg-div" aria-hidden /> : null}
          <button
            type="button"
            role="tab"
            aria-selected={o.id === value}
            className={`seg-btn ${o.id === value ? "is-active" : ""}`}
            onClick={() => onChange(o.id)}
          >
            {o.label}
          </button>
        </span>
      ))}
    </div>
  );
}
