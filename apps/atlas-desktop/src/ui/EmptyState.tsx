import { Search } from "lucide-react";

interface Props {
  title?: string;
  detail?: string;
  onClear?: () => void;
}

export default function EmptyState({
  title = "No se encontraron setups",
  detail = "Prueba otro activo, mercado o sesgo.",
  onClear,
}: Props) {
  return (
    <div className="empty-state" data-testid="empty-search">
      <Search size={18} strokeWidth={1.6} aria-hidden />
      <strong>{title}</strong>
      <span>{detail}</span>
      {onClear ? (
        <button type="button" className="btn-secondary is-compact" onClick={onClear}>
          Limpiar filtros
        </button>
      ) : null}
    </div>
  );
}
