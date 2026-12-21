"use client";

import { useEffect, useRef } from "react";
import { api } from "@/lib/api/client";

/** Counts one visit, and remembers for 7 days which ad brought the visitor. */
export function TrackClick({ slug, type }: { slug: string; type: "view" | "book" }) {
  const sent = useRef(false);
  useEffect(() => {
    if (sent.current) return;
    sent.current = true;
    const code = new URLSearchParams(window.location.search).get("c")?.slice(0, 40);
    api
      .POST("/api/v1/businesses/{slug}/clicks", {
        params: { path: { slug } },
        body: { type, code },
        keepalive: true,
      })
      .catch(() => undefined); // Counting must never get in the customer's way.
  }, [slug, type]);
  return null;
}
