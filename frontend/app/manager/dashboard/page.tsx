"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";

import { supabase } from "@/lib/supabase";

import { useAuth } from "@/contexts/AuthContext";
import {
  ListChecks, Ticket, MessagesSquare, CheckCircle2, Clock, Activity, ArrowRight, Loader2
} from "lucide-react";

export default function ManagerDashboardPage() {
  const { user } = useAuth();
  const [metrics, setMetrics] = useState({
    pendingApprovals: 0,
    activeTickets: 0,
    closedTickets: 0,
    totalConversations: 0,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);


  useEffect(() => {
    if (!user) return;

    const loadManagerDashboard = async () => {
      try {
        // 1. Fetch pending approvals count
        const { count: pendingAppCount, error: appErr } = await supabase
          .from("approvals")
          .select("*", { count: "exact", head: true })
          .eq("status", "pending");
        if (appErr) throw appErr;

        // 2. Fetch active tickets count
        const { count: activeTktCount, error: actErr } = await supabase
          .from("tickets")
          .select("*", { count: "exact", head: true })
          .neq("status", "closed");
        if (actErr) throw actErr;

        // 3. Fetch closed tickets count
        const { count: closedTktCount, error: clsErr } = await supabase
          .from("tickets")
          .select("*", { count: "exact", head: true })
          .eq("status", "closed");
        if (clsErr) throw clsErr;

        // 4. Fetch total conversations count
        const { count: totalConvCount, error: convErr } = await supabase
          .from("conversations")
          .select("*", { count: "exact", head: true });
        if (convErr) throw convErr;

        setMetrics({
          pendingApprovals: pendingAppCount || 0,
          activeTickets: activeTktCount || 0,
          closedTickets: closedTktCount || 0,
          totalConversations: totalConvCount || 0,
        });

      } catch (err) {
        console.error("Error loading manager dashboard metrics:", err);
        setError("Unable to load support counts.");
      } finally {
        setLoading(false);
      }
    };

    loadManagerDashboard();
  }, [user]);

  if (loading) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center min-h-[50vh]">
        <Loader2 className="w-8 h-8 animate-spin text-indigo-600 dark:text-indigo-400 mb-2" />
        <p className="text-zinc-500 dark:text-zinc-400 text-xs font-medium">Loading overview…</p>
      </div>
    );
  }

  const {pendingApprovals, activeTickets, closedTickets, totalConversations} = metrics;
  const total = activeTickets + closedTickets;
  const percent = total ? Math.round(100 * closedTickets / total) : 0;
  const stats = [
    {label: "Pending approvals", value: pendingApprovals, Icon: Clock, tone: "amber"},
    {label: "Open tickets", value: activeTickets, Icon: Ticket, tone: "blue"},
    {label: "Closed tickets", value: closedTickets, Icon: CheckCircle2, tone: "green"},
    {label: "Conversations", value: totalConversations, Icon: MessagesSquare, tone: "violet"},
  ];

  return (
    <div className="workspace">
      <div className="hero">
        <div className="hero-art" aria-hidden="true"><span className="orb" /></div>
        <div className="relative">
          <div className="eyebrow">Manager workspace</div>
          <h1>Support overview</h1>
          <p>{error ? "Counts are unavailable right now." : pendingApprovals ?
            `${pendingApprovals} ${pendingApprovals === 1 ? "request needs" : "requests need"} your decision.` :
            "You’re all caught up. No requests are waiting for review."}</p>
          <Link href="/manager/approvals" className="cta">Review queue <ArrowRight size={16}/></Link>
        </div>
      </div>
      {error && <p role="alert">{error} <button className="underline" onClick={() => location.reload()}>Retry</button></p>}
      <div className="stat-grid">
        {stats.map(({label,value,Icon,tone}) =>
          <div key={label} className="panel stat">
            <span className={"tile "+tone}><Icon size={19}/></span>
            <div><p>{label}</p><strong>{error ? "—" : value.toLocaleString()}</strong></div>
          </div>
        )}
      </div>
      <div className="grid md:grid-cols-2 gap-5">
        <section className="panel">
          <h2>Ticket status</h2>
          <div className="distribution">
            <div className="ring" style={{background: total && !error ? `conic-gradient(#10b981 ${closedTickets / total * 100}%, #6366f1 0)` : "var(--line)"}}>
              <div><strong>{total && !error ? percent+"%" : "—"}</strong><span>Closed</span></div>
            </div>
            <div className="grow space-y-3">
              <p><i/>Open <b>{error ? "—" : activeTickets}</b></p>
              <p><i/>Closed <b>{error ? "—" : closedTickets}</b></p>
              <p className="border-t border-zinc-200 dark:border-zinc-800 pt-3">Total <b>{error ? "—" : total}</b></p>
            </div>
          </div>
        </section>
        <section className="panel">
          <h2>Quick access</h2>
          <Link className="shortcut" href="/manager/approvals">
            <span className="tile violet"><ListChecks size={20}/></span>
            <div>Refund approvals<p>Review orders and policy details</p></div><ArrowRight size={17}/>
          </Link>
          <Link className="shortcut" href="/manager/telemetry">
            <span className="tile blue"><Activity size={20}/></span>
            <div>AI analytics<p>Explore model usage, cost and latency</p></div><ArrowRight size={17}/>
          </Link>
        </section>
      </div>
    </div>
  );
}
