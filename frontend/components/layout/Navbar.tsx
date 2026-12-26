"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/contexts/AuthContext";
import { LogOut, LayoutGrid, MessagesSquare, Ticket, Activity, ListChecks } from "lucide-react";
import { ThemeToggle } from "./ThemeToggle";

export default function Navbar() {
  const { user, role, logout } = useAuth();
  const path = usePathname();
  if (!user || !role) return <div className="absolute right-4 top-4 z-10"><ThemeToggle /></div>;
  const manager = role === "manager";
  const links = manager ? [
    { href: "/manager/dashboard", label: "Overview", Icon: LayoutGrid },
    { href: "/manager/approvals", label: "Approvals", Icon: ListChecks },
    { href: "/manager/telemetry", label: "Analytics", Icon: Activity },
  ] : [
    { href: "/dashboard", label: "Overview", Icon: LayoutGrid },
    { href: "/chat", label: "Chats", Icon: MessagesSquare },
    { href: "/tickets", label: "Tickets", Icon: Ticket },
  ];
  return (
    <nav className="topbar" aria-label="Workspace">
      <Link href={links[0].href} className="wordmark">
        <span className="orb" />Triager.io
        <small className="hidden lg:block">{manager ? "Manager" : "Support"}</small>
      </Link>
      <div className="tabs">
        {links.map(({ href, label, Icon }) =>
          <Link key={href} href={href} aria-current={path.startsWith(href) ? "page" : undefined}>
            <Icon size={16} />{label}
          </Link>
        )}
      </div>
      <div className="flex items-center gap-2">
        <ThemeToggle />
        <span title={user.email} className="avatar">{user.email?.[0]?.toUpperCase()}</span>
        <button onClick={logout} aria-label="Sign out" title="Sign out" className="p-2 text-zinc-500 hover:text-indigo-500"><LogOut size={17}/></button>
      </div>
    </nav>
  );
}
