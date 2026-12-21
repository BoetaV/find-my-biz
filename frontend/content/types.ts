/** A string is a paragraph and a list is a list. Links look like [words](/address). */
export type Section = { id: string; heading: string; body: (string | string[])[] };
