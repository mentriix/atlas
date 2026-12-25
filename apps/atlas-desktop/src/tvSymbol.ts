import type { Marco } from "./types";

const FUTUROS: Record<string, string> = {
  AUD: "CME:6A1!",
  BTC: "CME:BTC1!",
  BZ: "NYMEX:BZ1!",
  CAD: "CME:6C1!",
  CC: "ICEUS:CC1!",
  CHF: "CME:6S1!",
  CL: "NYMEX:CL1!",
  CT: "ICEUS:CT1!",
  DXY: "TVC:DXY",
  ES: "CME_MINI:ES1!",
  ETH: "CME:ETH1!",
  EUR: "CME:6E1!",
  GBP: "CME:6B1!",
  GC: "COMEX:GC1!",
  GF: "CME:GF1!",
  HE: "CME:HE1!",
  HG: "COMEX:HG1!",
  HO: "NYMEX:HO1!",
  JPY: "CME:6J1!",
  KC: "ICEUS:KC1!",
  LE: "CME:LE1!",
  MXN: "CME:6M1!",
  NG: "NYMEX:NG1!",
  NIY: "CME:NIY1!",
  NQ: "CME_MINI:NQ1!",
  NZD: "CME:6N1!",
  OJ: "ICEUS:OJ1!",
  PA: "NYMEX:PA1!",
  PL: "NYMEX:PL1!",
  RB: "NYMEX:RB1!",
  RTY: "CME_MINI:RTY1!",
  SB: "ICEUS:SB1!",
  SI: "COMEX:SI1!",
  YM: "CBOT_MINI:YM1!",
  ZB: "CBOT:ZB1!",
  ZC: "CBOT:ZC1!",
  ZF: "CBOT:ZF1!",
  ZL: "CBOT:ZL1!",
  ZM: "CBOT:ZM1!",
  ZN: "CBOT:ZN1!",
  ZS: "CBOT:ZS1!",
  ZW: "CBOT:ZW1!",
};

const HYPERLIQUID: Record<string, string> = {
  AAPL: "NASDAQ:AAPL",
  ADA: "BINANCE:ADAUSDT",
  BNB: "BINANCE:BNBUSDT",
  DOGE: "BINANCE:DOGEUSDT",
  HYPE: "BINANCE:HYPEUSDT",
  SOL: "BINANCE:SOLUSDT",
  TRX: "BINANCE:TRXUSDT",
  XRP: "BINANCE:XRPUSDT",
  "xyz:EUR": "FXCM:EURUSD",
  "xyz:GOLD": "TVC:GOLD",
  "xyz:JPY": "FXCM:USDJPY",
  "xyz:SILVER": "TVC:SILVER",
  "xyz:SP500": "TVC:SPX",
  "xyz:TSLA": "NASDAQ:TSLA",
  "xyz:XYZ100": "NASDAQ:NDX",
};

const CFD: Record<string, string> = {
  GER40: "TVC:DEU40",
  NDX100: "NASDAQ:NDX",
  UKOUSD: "TVC:UKOIL",
  USOUSD: "TVC:USOIL",
};

const INTERVALO: Record<Marco, string> = {
  "1W": "W",
  "4D": "D",
  "2D": "D",
  "1D": "D",
  "4H": "240",
  "1H": "60",
  "30m": "30",
  "10m": "15",
  "5m": "5",
};

export function simboloTradingView(activo: string | null | undefined): string | null {
  if (!activo) return null;
  const clave = activo.trim();
  if (FUTUROS[clave]) return FUTUROS[clave];
  if (HYPERLIQUID[clave]) return HYPERLIQUID[clave];
  if (CFD[clave]) return CFD[clave];
  if (/^[A-Z]{6}$/.test(clave)) return `FXCM:${clave}`;
  return null;
}

export function intervaloTradingView(marco: Marco): string {
  return INTERVALO[marco] ?? "D";
}
