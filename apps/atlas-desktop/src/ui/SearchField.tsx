import { Search, X } from "lucide-react";

interface Props {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  compact?: boolean;
}

export default function SearchField({ value, onChange, placeholder = "Buscar activo", compact = false }: Props) {
  return (
    <label className={`search-wrap ${compact ? "is-compact" : ""}`}>
      <Search size={14} strokeWidth={1.6} aria-hidden />
      <input
        className="search"
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      {value ? (
        <button
          type="button"
          className="search-clear"
          aria-label="Limpiar búsqueda"
          onClick={() => onChange("")}
        >
          <X size={14} strokeWidth={1.6} />
        </button>
      ) : null}
    </label>
  );
}
