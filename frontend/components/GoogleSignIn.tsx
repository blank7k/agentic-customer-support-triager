"use client";

import { useEffect, useState } from "react";
import { configured, supabase } from "@/lib/supabase";

export default function GoogleSignIn({ disabled }: { disabled: boolean }) {
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const reset = () => setPending(false);
    window.addEventListener("pageshow", reset);
    return () => window.removeEventListener("pageshow", reset);
  }, []);

  async function signIn() {
    if (pending || disabled) return;
    if (!configured) return setNotice("Account access is offline in this build.");
    setNotice("");
    setPending(true);
    try {
      // Avoid navigating to a raw provider-disabled error on unconfigured projects.
      const settings = await fetch(process.env.NEXT_PUBLIC_SUPABASE_URL + "/auth/v1/settings", {
        headers: { apikey: process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY! },
        signal: AbortSignal.timeout(8000),
      });
      if (!settings.ok) throw new Error("Auth unavailable");
      if (!(await settings.json()).external?.google) {
        setNotice("Google sign-in isn't enabled yet. You can use email below.");
        setPending(false);
        return;
      }
      const { error } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: { redirectTo: window.location.origin + "/login" },
      });
      if (error) throw error;
    } catch {
      setNotice("Google sign-in is unavailable. Please retry or use email below.");
      setPending(false);
    }
  }

  return (
    <>
      <button type="button" onClick={signIn} disabled={disabled || pending}
        className="flex w-full items-center justify-center rounded-md border border-zinc-300 bg-white px-4 py-3 text-sm font-semibold text-zinc-900 hover:bg-zinc-50 disabled:opacity-60">
        {pending ? "Connecting to Google..." : "Continue with Google"}
      </button>
      {notice && <p role="alert" className="mt-3 text-sm text-amber-800 dark:text-amber-300">{notice}</p>}
      <div className="my-5 flex items-center gap-3 text-xs text-zinc-500 dark:text-zinc-400">
        <span className="h-px flex-1 bg-zinc-300" />or use email<span className="h-px flex-1 bg-zinc-300" />
      </div>
    </>
  );
}
