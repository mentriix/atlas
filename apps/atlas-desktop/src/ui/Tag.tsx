interface Props {
  grade: string;
}

export default function Tag({ grade }: Props) {
  const kind = grade === "A+" ? "is-ap" : grade === "A" ? "is-a" : "is-other";
  return <span className={`tag-grade tier-slot ${kind}`}>{grade}</span>;
}
