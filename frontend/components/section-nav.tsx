"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { buttonVariants } from "@/components/ui/button";
import { splitPath } from "@/lib/languages";
import { cn } from "@/lib/utils";

type Props = { label: string; items: { href: string; text: string }[] };

export function SectionNav({ label, items }: Props) {
  // The server sees the inner address, with /en in front.
  const path = splitPath(usePathname()).rest;
  // The longest match wins, so /admin is not also active on /admin/campaigns.
  const active = items
    .filter(({ href }) => path === href || path.startsWith(`${href}/`))
    .sort((a, b) => b.href.length - a.href.length)[0];
  return (
    <nav aria-label={label} className="mb-8 flex flex-wrap gap-2 border-b pb-4">
      {items.map((item) => (
        <Link
          key={item.href}
          href={item.href}
          aria-current={item === active ? "page" : undefined}
          className={cn(buttonVariants({ variant: item === active ? "secondary" : "ghost" }))}
        >
          {item.text}
        </Link>
      ))}
    </nav>
  );
}
