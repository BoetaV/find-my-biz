import { useLocale, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { components } from "@/lib/api/schema";
import { languageOf, pathIn } from "@/lib/languages";
import { tradeName } from "@/lib/trade-names";
import { cn } from "@/lib/utils";

type Props = {
  categories: components["schemas"]["TradeCategoryOut"][];
  places: components["schemas"]["PlaceOut"][];
  trade?: string;
  place?: string;
  province?: string;
  className?: string;
};

/** A plain HTML form, so search works before (or without) JavaScript. */
export function SearchForm({ categories, places, trade, place, province, className }: Props) {
  const t = useTranslations("Search");
  const language = languageOf(useLocale());
  const provinces = places.filter(({ kind }) => kind === "province");
  // Customers say which town or suburb they are in. A whole district is too big to search.
  const towns = places.filter(({ kind }) => kind === "town" || kind === "suburb");
  const chosen = province ?? (provinces.length === 1 ? provinces[0]?.slug : undefined);
  return (
    <form
      action={pathIn(language, "/find")}
      role="search"
      className={cn(
        "grid gap-3.5 rounded-xl bg-muted p-5 md:grid-cols-2 md:items-end",
        className,
      )}
    >
      <div className="grid gap-2">
        <Label htmlFor="trade" className="font-semibold">
          {t("trade")}
        </Label>
        <select
          id="trade"
          name="trade"
          required
          defaultValue={trade ?? ""}
          className="h-12 w-full min-w-0 rounded-lg border border-input bg-background px-3 text-base"
        >
          <option value="" disabled>
            {t("tradePlaceholder")}
          </option>
          {categories.map((category) => (
            <optgroup key={category.slug} label={tradeName(language, category)}>
              {category.trades.map((item) => (
                <option key={item.slug} value={item.slug}>
                  {tradeName(language, item)}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
      </div>
      <div className="grid gap-2">
        <Label htmlFor="province" className="font-semibold">
          {t("province")}
        </Label>
        <select
          id="province"
          name="province"
          required
          defaultValue={chosen ?? ""}
          className="h-12 w-full min-w-0 rounded-lg border border-input bg-background px-3 text-base"
        >
          <option value="" disabled>
            {t("provincePlaceholder")}
          </option>
          {provinces.map((item) => (
            <option key={item.slug} value={item.slug}>
              {item.name}
            </option>
          ))}
        </select>
      </div>
      <div className="grid gap-2">
        <Label htmlFor="place" className="font-semibold">
          {t("place")}
        </Label>
        <Input
          id="place"
          name="place"
          required
          minLength={2}
          maxLength={80}
          defaultValue={place}
          list="places"
          autoComplete="address-level2"
          placeholder={t("placeHint")}
          className="bg-background"
        />
        <datalist id="places">
          {towns.flatMap((item) => [
            <option key={item.slug} value={item.name} label={item.parent_name ?? undefined} />,
            ...item.aliases.map((alias) => (
              <option key={`${item.slug}-${alias}`} value={alias} label={item.name} />
            )),
          ])}
        </datalist>
      </div>
      <Button type="submit" variant="highlight" className="md:px-8">
        {t("submit")}
      </Button>
    </form>
  );
}
