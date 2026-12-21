import { useTranslations } from "next-intl";
import { buttonVariants } from "@/components/ui/button";
import { whatsappLink } from "@/lib/format";
import { cn } from "@/lib/utils";

export const whatsappClass = cn(
  buttonVariants(),
  "bg-whatsapp text-whatsapp-foreground hover:bg-whatsapp/90",
);

type Props = { name: string; className?: string } & (
  | { slug: string } // A new enquiry: goes through our tracked link.
  | { phone: string; message: string } // About an existing booking: straight to the chat.
);

export function WhatsappButton({ name, className, ...target }: Props) {
  const t = useTranslations("Profile");
  return (
    <a
      href={"slug" in target ? `/w/${target.slug}` : whatsappLink(target.phone, target.message)}
      aria-label={t("whatsappLabel", { name })}
      rel="nofollow"
      className={cn(whatsappClass, className)}
    >
      {t("whatsapp")}
    </a>
  );
}
