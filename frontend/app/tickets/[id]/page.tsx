"use client";

import { use } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { supabase } from "@/lib/supabase";
import { useAuth } from "@/contexts/AuthContext";

export default function TicketDetail({params}: {params: Promise<{id:string}>}) {
  const {id} = use(params);
  const {user} = useAuth();
  const {data, error} = useQuery({
    queryKey: ["ticket", user?.id, id],
    queryFn: async () => {
      const ticket = await supabase.from("tickets").select("subject,status,category,conversation_id,created_at").eq("id",id).single();
      if (ticket.error) throw ticket.error;
      const history = await supabase.from("messages").select("id,sender,content,created_at")
        .eq("conversation_id",ticket.data.conversation_id).order("created_at");
      if (history.error) throw history.error;
      return {ticket: ticket.data, history: history.data};
    },
    refetchInterval: 15000,
  });
  return <article className="w-full max-w-3xl mx-auto px-5 py-10">
    <Link className="underline text-sm" href="/tickets">Back to my tickets</Link>
    {error ? <p role="alert" className="mt-6">This ticket is unavailable. Check the link and your connection.</p> :
      !data ? <p className="mt-6">Loading ticket...</p> : <>
      <p className="mt-8 uppercase text-xs tracking-wide">{data.ticket.category} / {data.ticket.status.replaceAll("_"," ")}</p>
      <h1 className="mt-2 text-3xl font-bold break-words">{data.ticket.subject}</h1>
      <p className="mt-2 text-sm">Opened {new Date(data.ticket.created_at).toLocaleString()}</p>
      <h2 className="mt-9 mb-4 font-semibold">Conversation history</h2>
      {!data.history.length && <p>No messages yet.</p>}
      {data.history.map(m => <div key={m.id} className="border-t border-zinc-300 py-4">
        <p className="text-xs font-medium">{m.sender === "customer" ? "You" : "Support"} &middot; {new Date(m.created_at).toLocaleString()}</p>
        <p className="mt-2 whitespace-pre-line break-words">{m.content}</p>
      </div>)}
      <Link className="inline-block mt-6 rounded-lg bg-teal-800 text-white px-5 py-3" href={"/chat/"+data.ticket.conversation_id}>Continue in chat</Link>
    </>}
  </article>;
}
