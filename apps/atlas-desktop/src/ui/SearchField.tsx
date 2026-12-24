interface Props {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  compact?: boolean;
}

export default function SearchField({ value, onChange, placeholder = "Buscar activo", compact = false }: Props) {
  return (
    <label className={`search-wrap ${compact ? "is-compact" : ""}`}>
      <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden>
        <circle cx="7.1" cy="7.1" r="4.2" stroke="currentColor" strokeWidth="1.6" />
        <path d="M10.3 10.3 13.4 13.4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </svg>
      <input
        className="search"
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  );
}
