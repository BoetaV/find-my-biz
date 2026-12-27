const MAX_SIDE = 1600;

/**
 * Shrink a photo on the phone before upload, to save the owner's data. A logo or a cut-out picture
 * can have a clear background, which JPEG would turn black, so `keepClear` makes a PNG of those.
 */
export async function resizePhoto(file: File, keepClear = false): Promise<Blob> {
  const type = keepClear && file.type !== "image/jpeg" ? "image/png" : "image/jpeg";
  try {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    const small = await new Promise<Blob | null>((done) =>
      canvas.toBlob(done, type, 0.85),
    );
    return small && small.size < file.size ? small : file;
  } catch {
    return file; // The API decides whether it is a usable photo.
  }
}
