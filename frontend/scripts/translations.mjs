// Writes a sheet for the person who checks a translation: node scripts/translations.mjs xh
import { readFileSync, writeFileSync } from "node:fs";

const read = (name) =>
  JSON.parse(readFileSync(new URL(`../messages/${name}.json`, import.meta.url), "utf8"));
const flat = (value, prefix = "") =>
  Object.entries(value).flatMap(([key, item]) =>
    typeof item === "string" ? [[prefix + key, item]] : flat(item, `${prefix}${key}.`),
  );

const language = process.argv[2];
if (language !== "xh" && language !== "af") throw new Error("Give a language: xh or af");
const english = Object.fromEntries(flat(read("en")));
const rows = [
  ["Place", "English", "Draft", "Correction", "Remark"],
  ...flat(read(language)).map(([key, text]) => [key, english[key] ?? "", text]),
  ...Object.entries(read("trades")).map(([slug, names]) => [
    `Trade: ${slug}`,
    slug.replaceAll("-", " "),
    names[language],
  ]),
  ...Object.entries(read("services")).map(([name, names]) => ["Service", name, names[language]]),
];
// Semicolons and the mark at the start let Excel open it in columns with the right letters.
const cell = (text = "") => `"${text.replaceAll('"', '""')}"`;
const sheet = rows.map((row) => Array.from({ length: 5 }, (_, i) => cell(row[i])).join(";"));
const file = `translations-${language}.csv`;
writeFileSync(file, `\uFEFF${sheet.join("\r\n")}\r\n`);
console.log(`frontend/${file}: ${rows.length - 1} texts`);
