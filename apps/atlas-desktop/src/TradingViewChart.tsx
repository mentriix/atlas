import { useEffect, useRef, useState } from "react";
import { intervaloTradingView, simboloTradingView } from "./tvSymbol";
import type { Marco } from "./types";

interface Props {
  activo: string;
  marco: Marco;
}

export default function TradingViewChart({ activo, marco }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const pending = useRef<Promise<void> | null>(null);
  const simbolo = simboloTradingView(activo);
  const [fallo, setFallo] = useState(false);

  useEffect(() => {
    setFallo(false);
    let cancelled = false;

    const montar = async () => {
      if (pending.current) await pending.current;
      const nodo = host.current;
      if (cancelled || !nodo || !simbolo) return;
      nodo.replaceChildren();
      const widget = document.createElement("div");
      widget.className = "tradingview-widget-container__widget";
      widget.style.height = "100%";
      widget.style.width = "100%";
      const script = document.createElement("script");
      script.src = "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js";
      script.type = "text/javascript";
      script.async = true;
      script.text = JSON.stringify({
        autosize: true,
        symbol: simbolo,
        interval: intervaloTradingView(marco),
        timezone: "Etc/UTC",
        theme: "dark",
        style: "1",
        locale: "es",
        backgroundColor: "#0B0B0D",
        gridColor: "rgba(255, 255, 255, 0.06)",
        hide_top_toolbar: false,
        hide_legend: false,
        allow_symbol_change: true,
        save_image: false,
        calendar: false,
        hide_volume: false,
        support_host: "https://www.tradingview.com",
      });
      pending.current = new Promise((resolve) => {
        script.addEventListener("load", () => resolve(), { once: true });
        script.addEventListener("error", () => {
          if (!cancelled) setFallo(true);
          resolve();
        }, { once: true });
      });
      nodo.appendChild(widget);
      nodo.appendChild(script);
      await pending.current;
      pending.current = null;
      if (cancelled) nodo.replaceChildren();
    };

    void montar();
    return () => {
      cancelled = true;
    };
  }, [simbolo, marco]);

  if (!simbolo) {
    return (
      <div className="chart-wrap tv-fallback" data-testid="tv-fallback">
        <div className="chart-empty">
          Sin mapeo directo a TradingView para {activo || "este activo"}. Usa Zonas S&D o elige otro símbolo.
        </div>
      </div>
    );
  }

  if (fallo) {
    return (
      <div className="chart-wrap tv-fallback" data-testid="tv-fallback">
        <div className="chart-empty">No se pudo cargar el gráfico de TradingView.</div>
      </div>
    );
  }

  return (
    <div className="chart-wrap tv-wrap" data-testid="tv-chart">
      <div ref={host} className="tradingview-widget-container" />
    </div>
  );
}
