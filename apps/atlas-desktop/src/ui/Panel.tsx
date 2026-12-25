import type { HTMLAttributes, ReactNode } from "react";

interface Props extends HTMLAttributes<HTMLElement> {
  children: ReactNode;
  as?: "section" | "div" | "header";
}

export default function Panel({ children, as = "section", className = "", ...rest }: Props) {
  const Tag = as;
  return (
    <Tag className={`island glass-panel ${className}`.trim()} {...rest}>
      {children}
    </Tag>
  );
}
