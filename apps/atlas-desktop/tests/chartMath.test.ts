import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  aUnixSegundos,
  clampXInicio,
  esMarcoIntradia,
  mensajeSinVelas,
  normalizarVelas,
} from "../src/chartMath.ts";

describe("normalizarVelas", () => {
  it("ordena, deduplica y descarta OHLC inválido", () => {
    const out = normalizarVelas([
      { time: 300, open: 3, high: 4, low: 2, close: 3.5, tiempo: "c" },
      { time: 100, open: 1, high: 2, low: 0.5, close: 1.5, tiempo: "a" },
      { time: 100, open: 1.1, high: 2.1, low: 0.6, close: 1.6, tiempo: "a2" },
      { time: 200, open: Number.NaN, high: 3, low: 1, close: 2, tiempo: "bad" },
      { time: 250, open: 2, high: 3, low: 1, close: undefined as unknown as number, tiempo: "bad2" },
      null,
    ]);
    assert.deepEqual(out.map((v) => v.time), [100, 300]);
    assert.equal(out[0].close, 1.6);
  });

  it("acepta timestamps intradía ISO y milisegundos de 5m", () => {
    const iso = aUnixSegundos("2026-12-25T14:05:00Z");
    assert.equal(iso, 1_798_207_500);
    const ms = aUnixSegundos(1_798_207_500_000);
    assert.equal(ms, 1_798_207_500);
    const out = normalizarVelas([
      { time: "2026-12-25T14:10:00Z" as unknown as number, open: 2, high: 3, low: 1, close: 2.5, tiempo: "b" },
      { time: "2026-12-25T14:05:00Z" as unknown as number, open: 1, high: 2, low: 0.5, close: 1.5, tiempo: "a" },
    ]);
    assert.equal(out.length, 2);
    assert.ok(out[0].time < out[1].time);
    assert.equal(esMarcoIntradia("5m"), true);
    assert.equal(esMarcoIntradia("1D"), false);
  });
});

describe("mensajeSinVelas", () => {
  it("explica el marco vacío sin tumbar el gráfico", () => {
    assert.equal(mensajeSinVelas("5m"), "Sin velas locales disponibles en 5m para este activo");
    assert.equal(normalizarVelas([]).length, 0);
  });
});

describe("clampXInicio", () => {
  const velas = [{ time: 100 }, { time: 200 }, { time: 300 }, { time: 400 }];

  it("clampa a 0 cuando el origen de la zona queda a la izquierda del viewport", () => {
    const x = clampXInicio({
      unixInicio: 100,
      velas,
      timeToCoordinate: () => null,
      visibleFrom: 2,
      visibleTo: 3,
      plotWidth: 800,
    });
    assert.equal(x, 0);
  });

  it("usa la coordenada real cuando el origen sigue visible", () => {
    const x = clampXInicio({
      unixInicio: 200,
      velas,
      timeToCoordinate: (t) => (t === 200 ? 120 : null),
      visibleFrom: 0,
      visibleTo: 3,
      plotWidth: 800,
    });
    assert.equal(x, 120);
  });

  it("no descarta la zona si el timestamp no coincide con una vela", () => {
    const x = clampXInicio({
      unixInicio: 250,
      velas,
      timeToCoordinate: (t) => (t === 200 ? 80 : t === 300 ? 160 : null),
      visibleFrom: 0,
      visibleTo: 3,
      plotWidth: 800,
    });
    assert.equal(x, 80);
  });
});
