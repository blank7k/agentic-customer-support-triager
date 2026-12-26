"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { supabase, configured } from "@/lib/supabase";
import { Session, User } from "@supabase/supabase-js";
import { useRouter } from "next/navigation";

interface AuthContextType {
  user: User | null;
  session: Session | null;
  role: "customer" | "manager" | null;
  isLoading: boolean;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [role, setRole] = useState<"customer" | "manager" | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  const cache = useQueryClient();
  useEffect(() => {
    let previous: string | undefined;
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, current) => {
      const next = configured ? current : null;
      if (previous !== next?.user.id) cache.clear();
      previous = next?.user.id;
      setSession(next);
      setUser(next?.user ?? null);
      setRole(next ? (next.user.app_metadata?.role === "manager" ? "manager" : "customer") : null);
      setIsLoading(false);
    });
    return () => subscription.unsubscribe();
  }, [cache]);

  const logout = async () => {
    const { error } = await supabase.auth.signOut({ scope: "local" });
    if (error) {
      window.alert("Sign out failed. Please reconnect and try again.");
      return;
    }
    cache.clear();
    router.replace("/login");
  };

  return (
    <AuthContext.Provider value={{ user, session, role, isLoading, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return context;
};
