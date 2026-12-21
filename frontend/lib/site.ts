export const siteUrl = () => (process.env.SITE_URL || "http://localhost:3100").replace(/\/$/, "");
