import { ImageResponse } from "next/og";
import messages from "@/messages/en.json";

export const alt = messages.Meta.title;
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

// Image rendering cannot read CSS variables, so the brand colours are repeated here.
export default function OpenGraphImage() {
  return new ImageResponse(
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        padding: 96,
        background: "#1438a6",
        color: "#ffffff",
      }}
    >
      <div style={{ width: 72, height: 72, borderRadius: 36, background: "#ff7a1f" }} />
      <div style={{ fontSize: 120, marginTop: 32 }}>Khangela</div>
      <div style={{ fontSize: 46, marginTop: 16 }}>{messages.Home.heading}</div>
    </div>,
    size,
  );
}
