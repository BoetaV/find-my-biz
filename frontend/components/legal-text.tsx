import type { ReactNode } from "react";
import { Link } from "@/lib/navigation";

/** [[a gap]], [words](address) and **strong words**. */
const SPECIAL = /(\[\[[^\]]+\]\]|\[[^\]]+\]\([^)]+\)|\*\*[^*]+\*\*)/;

/** Writes our own legal texts and contact details. Not for text from users. */
export function LegalText({ children }: { children: string }): ReactNode {
  return children.split(SPECIAL).map((part, index) => {
    if (part.startsWith("[["))
      return (
        <mark key={index} className="rounded-sm bg-highlight/25 px-1 text-foreground">
          {part.slice(1, -1)}
        </mark>
      );
    if (part.startsWith("**")) return <strong key={index}>{part.slice(2, -2)}</strong>;
    const [, words, address] = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(part) ?? [];
    if (!words || !address) return part;
    const look = "break-words text-primary underline";
    return address.startsWith("/") ? (
      <Link key={index} href={address} className={look}>
        {words}
      </Link>
    ) : (
      <a key={index} href={address} className={look}>
        {words}
      </a>
    );
  });
}
