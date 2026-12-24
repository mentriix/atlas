import { useLayoutEffect, useRef } from "react";

export function useSnapRows(enabled: boolean, selector: string) {
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    const shell = el?.parentElement;
    if (!el || !shell || !enabled) return;
    const snap = () => {
      el.style.height = "";
      el.style.maxHeight = "";
      void el.offsetHeight;
      const top = el.getBoundingClientRect().top;
      const limit = top + el.clientHeight;
      const nodes = [...el.querySelectorAll(selector)] as HTMLElement[];
      let lastFull = top;
      for (const node of nodes) {
        const box = node.getBoundingClientRect();
        if (box.bottom <= limit + 0.5) lastFull = Math.max(lastFull, box.bottom);
      }
      if (lastFull > top + 40) {
        const height = Math.round(lastFull - top);
        el.style.height = `${height}px`;
        el.style.maxHeight = `${height}px`;
      }
    };
    snap();
    const ro = new ResizeObserver(snap);
    ro.observe(shell);
    return () => ro.disconnect();
  }, [enabled, selector]);
  return ref;
}
