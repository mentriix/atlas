import symbol from "../assets/branding/atlas-symbol.svg";

export default function AtlasLogo({ size = 28 }: { size?: number }) {
  return (
    <img
      className="wordmark-mark"
      src={symbol}
      width={size}
      height={size}
      alt=""
      aria-hidden
    />
  );
}
