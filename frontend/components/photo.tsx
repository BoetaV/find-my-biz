import Image from "next/image";
import type { components } from "@/lib/api/schema";

type Props = {
  photo: components["schemas"]["PhotoOut"];
  alt: string;
  sizes: string;
  className?: string;
  eager?: boolean;
};

export function Photo({ photo, alt, sizes, className, eager }: Props) {
  return (
    <Image
      src={`/api/v1/photos/${photo.id}`}
      alt={alt}
      width={photo.width}
      height={photo.height}
      sizes={sizes}
      loading={eager ? "eager" : "lazy"}
      className={className}
    />
  );
}
