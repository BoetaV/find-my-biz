import { useLocale, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { components } from "@/lib/api/schema";
import { languageOf, pathIn } from "@/lib/languages";
import { tradeName } from "@/lib/trade-names";

type Props = {
  categories: components["schemas"]["TradeCategoryOut"][];
  places: components["schemas"]["PlaceOut"][];
  trade?: string;
  place?: string;
};

/** A plain HTML form, so search works before (or without) JavaScript. */
export function SearchForm({ categories, places, trade, place }: Props) {
  const t = useTranslations("Search");
  const language = languageOf(useLocale());
  return (
    <form
      action={pathIn(language, "/find")}
      role="search"
      className="grid gap-4 rounded-xl bg-secondary p-4 md:grid-cols-[1fr_1fr_auto] md:items-end md:p-6"
    >
      <div className="grid gap-2">
        <Label htmlFor="trade" className="text-base">
          {t("trade")}
        </Label>
        <select
          id="trade"
          name="trade"
          required
          defaultValue={trade ?? ""}
          className="h-11 w-full min-w-0 rounded-lg border border-input bg-background px-3 text-base"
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
        <Label htmlFor="place" className="text-base">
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
          {places.flatMap((item) => [
            <option key={item.slug} value={item.name} label={item.parent_name ?? undefined} />,
            ...item.aliases.map((alias) => (
              <option key={`${item.slug}-${alias}`} value={alias} label={item.name} />
            )),
          ])}
        </datalist>
      </div>
      <Button type="submit">{t("submit")}</Button>
    </form>
  );
}
