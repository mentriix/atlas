import atlasLogo3dLight from "../assets/atlas-logo-3d-light.png";

export default function AtlasLogo({ size = 28 }: { size?: number }) {
  return (
    <img
      className="wordmark-mark"
      src={atlasLogo3dLight}
      width={size}
      height={size}
      alt=""
      aria-hidden
    />
  );
}
