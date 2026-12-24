import { useEffect, useId, useRef, useState } from "react";

interface Option {
  id: string;
  label: string;
}

interface Props {
  label: string;
  value: string;
  options: Option[];
  onChange: (id: string) => void;
  testid?: string;
  align?: "down" | "left";
  toolbar?: boolean;
}

export default function Dropdown({ label, value, options, onChange, testid, align = "down", toolbar = false }: Props) {
  const [abierto, setAbierto] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const id = useId();
  const actual = options.find((o) => o.id === value)?.label ?? value;

  useEffect(() => {
    if (!abierto) return;
    const fuera = (e: MouseEvent) => {
      if (!root.current?.contains(e.target as Node)) setAbierto(false);
    };
    const tecla = (e: KeyboardEvent) => {
      if (e.key === "Escape") setAbierto(false);
    };
    document.addEventListener("mousedown", fuera);
    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("mousedown", fuera);
      document.removeEventListener("keydown", tecla);
    };
  }, [abierto]);

  return (
    <div className={`dd ${abierto ? "open" : ""} ${align === "left" ? "dd-left" : ""} ${toolbar ? "is-toolbar" : ""}`} ref={root}>
      <button
        type="button"
        className="dd-btn"
        aria-haspopup="listbox"
        aria-expanded={abierto}
        aria-controls={id}
        data-testid={testid}
        onClick={() => setAbierto((v) => !v)}
      >
        {label ? <span className="dd-k">{label}</span> : null}
        <span className="dd-v">{actual}</span>
        <Chevron />
      </button>
      {abierto && (
        <div className="dd-menu" role="listbox" id={id} data-testid={testid ? `${testid}-menu` : undefined}>
          {options.map((o) => (
            <button
              key={o.id}
              type="button"
              role="option"
              aria-selected={o.id === value}
              className={o.id === value ? "on" : ""}
              onClick={() => {
                onChange(o.id);
                setAbierto(false);
              }}
            >
              <Check />
              {o.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function Chevron() {
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden>
      <path d="M3 4.5 6 7.5 9 4.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function Check() {
  return (
    <svg className="dd-check" width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden>
      <path d="M2.4 6.2 4.8 8.6 9.6 3.4" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
