import atlasLogo3d from "../assets/atlas-logo-3d.png";

export default function AtlasLogo({ size = 28 }: { size?: number }) {
  return (
    <img
      className="wordmark-mark"
      src={atlasLogo3d}
      width={size}
      height={size}
      alt=""
      aria-hidden
    />
  );
}
