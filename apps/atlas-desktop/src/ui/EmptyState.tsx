interface Props {
  title?: string;
  detail?: string;
  onClear?: () => void;
}

export default function EmptyState({
  title = "Sin resultados para estos filtros",
  detail = "Prueba otro activo, mercado o sesgo.",
  onClear,
}: Props) {
  return (
    <div className="empty-state" data-testid="empty-search">
      <svg viewBox="0 0 16 16" fill="none" aria-hidden>
        <circle cx="7.1" cy="7.1" r="4.2" stroke="currentColor" strokeWidth="1.6" />
        <path d="M10.3 10.3 13.4 13.4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </svg>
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
