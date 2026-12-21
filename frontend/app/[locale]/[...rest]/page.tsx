import { notFound } from "next/navigation";

export const instant = false;

/** Addresses that match nothing else, so the message is in the reader's language. */
export default function UnknownPage() {
  notFound();
}
