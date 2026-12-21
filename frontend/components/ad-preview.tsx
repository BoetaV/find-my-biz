import { useTranslations } from "next-intl";
import { Photo } from "@/components/photo";
import type { components } from "@/lib/api/schema";

/** The text and photo exactly as they will run. */
export function AdPreview({
  ad,
}: {
  ad: Pick<components["schemas"]["OwnerCampaignOut"], "name" | "message" | "photo">;
}) {
  const t = useTranslations("Ads");
  return (
    <blockquote className="grid max-w-md gap-3 rounded-xl bg-muted p-4">
      <p className="break-words whitespace-pre-line">{ad.message}</p>
      {ad.photo && (
        <Photo
          photo={ad.photo}
          alt={t("photoAlt", { name: ad.name })}
          sizes="(min-width: 480px) 416px, 90vw"
          className="w-full rounded-lg"
        />
      )}
    </blockquote>
  );
}
