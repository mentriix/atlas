import { Check, ChevronDown } from "lucide-react";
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
  const [foco, setFoco] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const id = useId();
  const actual = options.find((o) => o.id === value)?.label ?? value;

  useEffect(() => {
    if (!abierto) return;
    const idx = Math.max(0, options.findIndex((o) => o.id === value));
    setFoco(idx);
    const fuera = (e: MouseEvent) => {
      if (!root.current?.contains(e.target as Node)) setAbierto(false);
    };
    const tecla = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setAbierto(false);
      }
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setFoco((i) => (i + 1) % options.length);
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        setFoco((i) => (i - 1 + options.length) % options.length);
      }
      if (e.key === "Enter") {
        e.preventDefault();
        const opcion = options[foco];
        if (opcion) {
          onChange(opcion.id);
          setAbierto(false);
        }
      }
    };
    document.addEventListener("mousedown", fuera);
    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("mousedown", fuera);
      document.removeEventListener("keydown", tecla);
    };
  }, [abierto, foco, onChange, options, value]);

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
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" || e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            setAbierto(true);
          }
        }}
      >
        {label ? <span className="dd-k">{label}</span> : null}
        <span className="dd-v">{actual}</span>
        <ChevronDown size={14} strokeWidth={1.6} aria-hidden />
      </button>
      {abierto && (
        <div className="dd-menu" role="listbox" id={id} data-testid={testid ? `${testid}-menu` : undefined}>
          {options.map((o, i) => (
            <button
              key={o.id}
              type="button"
              role="option"
              aria-selected={o.id === value}
              className={`${o.id === value ? "on" : ""} ${i === foco ? "is-focus" : ""}`.trim()}
              onMouseEnter={() => setFoco(i)}
              onClick={() => {
                onChange(o.id);
                setAbierto(false);
              }}
            >
              <Check className="dd-check" size={12} strokeWidth={1.6} />
              {o.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
