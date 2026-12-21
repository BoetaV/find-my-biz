import { useTranslations } from "next-intl";
import { buttonVariants } from "@/components/ui/button";
import { whatsappLink } from "@/lib/format";
import { cn } from "@/lib/utils";

type Props = { name: string; phone: string; message?: string; className?: string };

export function WhatsappButton({ name, phone, message, className }: Props) {
  const t = useTranslations("Profile");
  return (
    <a
      href={whatsappLink(phone, message ?? t("message", { name }))}
      aria-label={t("whatsappLabel", { name })}
      rel="nofollow"
      className={cn(
        buttonVariants(),
        "bg-whatsapp text-whatsapp-foreground hover:bg-whatsapp/90",
        className,
      )}
    >
      {t("whatsapp")}
    </a>
  );
}
