"use client";

import React, { useState } from "react";
import Link from "next/link";
import GoogleSignIn from "@/components/GoogleSignIn";
import { useRouter } from "next/navigation";
import { configured, supabase } from "@/lib/supabase";
import { useAuth } from "@/contexts/AuthContext";
import { ArrowRight, Loader2 } from "lucide-react";

export default function RegisterPage() {
  const { user, role, isLoading: authLoading } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const router = useRouter();

  // If already authenticated, redirect
  React.useEffect(() => {
    if (!authLoading && user && role) {
      if (role === "manager") {
        router.push("/manager/dashboard");
      } else {
        router.push("/dashboard");
      }
    }
  }, [user, role, authLoading, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!configured) return setError("Account access is offline in this build.");
    setLoading(true);
    setError(null);
    try {
      const { error } = await supabase.auth.signUp({ email: email.trim(), password, options: { emailRedirectTo: location.origin + "/login" } });
      if (error) setError(!error.status || error.status >= 500 ? "Account service unavailable. Try the demo or reconnect later." : error.message);
      else setSuccess(true);
    } catch {
      setError("Could not reach the account service. Try again later.");
    } finally {
      setLoading(false);
    }
  };

  if (success) {
    return (
      <div className="auth-screen flex-1 flex flex-col items-center justify-center p-6 bg-zinc-50 dark:bg-zinc-950">
        <div className="w-full max-w-md bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-8 shadow-sm text-center">
          <div className="flex justify-center mb-4">
            <span className="orb" aria-hidden="true" />
          </div>
          <h2 className="text-xl font-bold text-zinc-900 dark:text-white mb-2">Registration Successful!</h2>
          <p className="text-zinc-500 dark:text-zinc-400 text-sm mb-6">
            Please check your email inbox to confirm your email verification link before logging in.
          </p>
          <Link
            href="/login"
            className="inline-flex items-center space-x-2 py-2 px-4 bg-zinc-900 hover:bg-zinc-800 dark:bg-white dark:hover:bg-zinc-100 text-white dark:text-zinc-900 font-semibold rounded text-sm transition-colors"
          >
            <span>Go to Login</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-screen flex-1 flex flex-col items-center justify-center p-6 bg-zinc-50 dark:bg-zinc-950">
      <div className="w-full max-w-md bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 rounded-lg p-8 shadow-sm">
        
        {/* Header Icon & Intro */}
        <div className="flex flex-col items-center mb-6">
          <div className="flex flex-col items-center font-bold text-zinc-900 dark:text-white mb-2 text-2xl tracking-tight">
            <span className="orb" aria-hidden="true" />
            <span>Triager.io</span>
          </div>
          <p className="text-zinc-500 dark:text-zinc-400 text-sm text-center">
            Save your chats and follow up on tickets.
          </p>
        </div>

        {error && (
          <div className="mb-4 p-3 bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900/50 rounded text-red-600 dark:text-red-400 text-xs font-medium">
            {error}
          </div>
        )}

        <GoogleSignIn disabled={loading || authLoading} />
        <form onSubmit={handleSubmit} className="space-y-4">
          
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400 mb-1.5">
              Email Address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3 py-2 bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-800 rounded text-zinc-900 dark:text-white placeholder-zinc-400 focus:outline-none focus:ring-1 focus:ring-zinc-900 dark:focus:ring-white text-sm"
              placeholder="name@example.com"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400 mb-1.5">
              Password
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2 bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-800 rounded text-zinc-900 dark:text-white placeholder-zinc-400 focus:outline-none focus:ring-1 focus:ring-zinc-900 dark:focus:ring-white text-sm"
              placeholder="Min. 8 characters"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full flex items-center justify-center space-x-2 py-2.5 px-4 bg-zinc-900 hover:bg-zinc-800 dark:bg-white dark:hover:bg-zinc-100 text-white dark:text-zinc-900 font-semibold rounded text-sm transition-colors disabled:opacity-50"
          >
            {loading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <>
                <span>Sign Up</span>
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </form>
        <a href="/demo.html" className="block text-center text-sm underline mt-5">Try the demo without an account</a>

        <div className="mt-6 border-t border-zinc-200 dark:border-zinc-800 pt-4 text-center">
          <p className="text-zinc-500 dark:text-zinc-400 text-xs">
            Already have an account?{" "}
            <Link href="/login" className="font-semibold text-zinc-900 dark:text-white hover:underline">
              Log in instead
            </Link>
          </p>
        </div>

      </div>
    </div>
  );
}
