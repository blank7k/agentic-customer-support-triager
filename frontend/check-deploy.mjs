// Run before Next.js embeds the public configuration in browser bundles.
const preview = process.env.DEPLOY_TARGET === "preview";
if (preview && process.env.NEXT_PUBLIC_API_URL !== "http://localhost:8000") {
  throw new Error("Private preview requires the local SSH tunnel on port 8000");
}
const origins = preview
  ? ["NEXT_PUBLIC_SUPABASE_URL"]
  : ["PUBLIC_WEB_ORIGIN", "NEXT_PUBLIC_API_URL", "NEXT_PUBLIC_SUPABASE_URL"];
for (const name of origins) {
  const raw = process.env[name];
  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new Error("Invalid origin in " + name);
  }
  if (url.protocol !== "https:" || raw !== url.origin ||
      /(^|\.)localhost\.?$|^127\.|^0\.|^\[::1?\]$/.test(url.hostname)) {
    throw new Error(name + " must be a non-local HTTPS origin without a trailing slash");
  }
}

if (process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY === "sb_publishable_REPLACE_ME" ||
    !/^sb_publishable_[A-Za-z0-9_-]+$/.test(process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ?? "")) {
  throw new Error("Use a Supabase publishable key for the frontend");
}
