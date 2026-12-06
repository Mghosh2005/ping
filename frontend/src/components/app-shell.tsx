"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  Bell,
  Calendar,
  Compass,
  Flame,
  HeartHandshake,
  Kanban,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Repeat,
  Settings,
  ShieldCheck,
  User,
  X,
} from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { apiRequest } from "@/lib/api";
import { cn, getInitials } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/overview", label: "Overview", icon: LayoutDashboard },
  { href: "/discover", label: "Discover", icon: Flame },
  { href: "/explore", label: "Explore", icon: Compass },
  { href: "/matches", label: "Matches", icon: HeartHandshake },
  { href: "/outreach", label: "AI Outreach", icon: Mail },
  { href: "/pipeline", label: "Pipeline", icon: Kanban },
  { href: "/followups", label: "Follow-ups", icon: Repeat },
  { href: "/calendar", label: "Calendar", icon: Calendar },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/profile", label: "Profile", icon: User },
  { href: "/settings", label: "Settings", icon: Settings },
];

const MOBILE_NAV = [
  { href: "/overview", label: "Overview", icon: LayoutDashboard },
  { href: "/discover", label: "Discover", icon: Flame },
  { href: "/outreach", label: "Outreach", icon: Mail },
  { href: "/pipeline", label: "Pipeline", icon: Kanban },
];

interface NotificationItem {
  id: string;
  title: string;
  body: string;
  link: string;
  is_read: boolean;
  created_at: string;
}

export function AppShell({
  children,
  title,
  subtitle,
  actions,
}: {
  children: React.ReactNode;
  title?: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading, logout } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    if (user) {
      apiRequest<NotificationItem[]>("/users/me/notifications")
        .then(setNotifications)
        .catch(() => {});
    }
  }, [user, pathname]);

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-[#FAFAF7] flex items-center justify-center">
        <div className="flex items-center gap-3 text-sm text-[#777777]">
          <div className="w-8 h-8 rounded-xl bg-[#F6D94C] flex items-center justify-center font-bold text-[#171717] animate-pulse">
            P
          </div>
          Loading PING workspace...
        </div>
      </div>
    );
  }

  const isAdmin = user.role !== "USER";
  const unreadCount = notifications.filter((n) => !n.is_read).length;

  async function markRead(id: string) {
    try {
      await apiRequest(`/users/me/notifications/${id}/read`, { method: "POST" });
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    } catch {
      // ignore
    }
  }

  return (
    <div className="min-h-screen bg-[#FAFAF7] text-[#171717] flex flex-col lg:flex-row">
      {/* Desktop Persistent Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-64 lg:fixed lg:inset-y-0 bg-white border-r border-[#E8E7E1] z-30">
        <div className="px-5 py-5 flex items-center justify-between border-b border-[#E8E7E1]">
          <Link href="/overview" className="flex items-center gap-2.5">
            <span className="w-9 h-9 rounded-xl bg-[#F6D94C] flex items-center justify-center font-bold text-[#171717] text-lg shadow-sm">
              P
            </span>
            <div>
              <div className="font-bold tracking-tight text-[#171717] leading-none">PING</div>
              <div className="text-[11px] text-[#777777] mt-0.5">Make your first move</div>
            </div>
          </Link>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(item.href + "/");
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm transition-all",
                  active
                    ? "bg-[#F6D94C]/35 text-[#171717] font-semibold border border-[#F6D94C]/70"
                    : "text-[#555555] hover:bg-[#F5F4EE] hover:text-[#171717]"
                )}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}

          {isAdmin && (
            <Link
              href="/admin"
              className={cn(
                "flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm mt-3 border-t border-[#E8E7E1] pt-3 transition-all",
                pathname.startsWith("/admin")
                  ? "bg-[#171717] text-white font-semibold"
                  : "text-[#555555] hover:bg-[#F5F4EE] hover:text-[#171717]"
              )}
            >
              <ShieldCheck className="w-4 h-4 shrink-0" />
              <span>Admin Console</span>
            </Link>
          )}
        </nav>

        <div className="p-3 border-t border-[#E8E7E1]">
          <div className="flex items-center gap-2.5 p-2 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1]">
            <div className="w-8 h-8 rounded-full bg-[#171717] text-white text-xs font-semibold flex items-center justify-center shrink-0">
              {getInitials(user.full_name || user.email)}
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-xs font-semibold truncate">{user.full_name || "Set up profile"}</div>
              <div className="text-[11px] text-[#777777] truncate">{user.email}</div>
            </div>
            <button
              type="button"
              onClick={async () => {
                await logout();
                router.push("/login");
              }}
              title="Sign out"
              className="p-1.5 rounded-lg text-[#777777] hover:text-[#171717] hover:bg-[#EFECE3]"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 lg:pl-64 flex flex-col min-h-screen pb-20 lg:pb-0">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 bg-[#FAFAF7]/90 backdrop-blur border-b border-[#E8E7E1] px-4 sm:px-8 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0 flex-1">
            <Link href="/overview" className="lg:hidden w-8 h-8 rounded-xl bg-[#F6D94C] flex items-center justify-center font-bold text-[#171717] shrink-0">
              P
            </Link>
            <div className="min-w-0">
              {title && <h1 className="text-lg sm:text-xl font-bold tracking-tight truncate">{title}</h1>}
              {subtitle && <p className="text-xs sm:text-sm text-[#777777] truncate">{subtitle}</p>}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0 max-w-full">
            {actions}
            {!user.onboarding_completed && (
              <Link
                href="/onboarding"
                className="hidden sm:inline-flex items-center px-3 py-1.5 rounded-full text-xs font-semibold bg-[#F6D94C] text-[#171717]"
              >
                Finish Onboarding
              </Link>
            )}
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((o) => !o)}
                aria-label="Notifications"
                className="relative p-2 rounded-xl bg-white border border-[#E8E7E1] hover:bg-[#F5F4EE]"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[#171717] text-white text-[10px] flex items-center justify-center font-bold">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 bg-white border border-[#E8E7E1] rounded-2xl shadow-xl p-3 z-50">
                  <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#E8E7E1]">
                    <span className="text-xs font-semibold">Notifications</span>
                    <button onClick={() => setNotifOpen(false)} className="text-xs text-[#777777]">Close</button>
                  </div>
                  {notifications.length === 0 ? (
                    <p className="text-xs text-[#777777] py-4 text-center">No notifications yet.</p>
                  ) : (
                    <div className="space-y-2 max-h-64 overflow-y-auto">
                      {notifications.map((n) => (
                        <div
                          key={n.id}
                          onClick={() => {
                            markRead(n.id);
                            if (n.link) router.push(n.link);
                            setNotifOpen(false);
                          }}
                          className={cn(
                            "p-2.5 rounded-xl cursor-pointer transition border",
                            n.is_read ? "bg-white border-transparent" : "bg-[#F6D94C]/15 border-[#F6D94C]/40"
                          )}
                        >
                          <div className="text-xs font-semibold">{n.title}</div>
                          <div className="text-[11px] text-[#777777] mt-0.5">{n.body}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open menu"
              className="lg:hidden p-2 rounded-xl bg-white border border-[#E8E7E1]"
            >
              <Menu className="w-4 h-4" />
            </button>
          </div>
        </header>

        {!user.is_verified && (
          <div className="bg-[#F6D94C]/25 border-b border-[#F6D94C]/60 px-4 sm:px-8 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
            <span>Your email address is not verified yet. Verify to protect your account.</span>
            <Link href="/verify-email" className="font-semibold underline text-[#171717]">
              Verify Email
            </Link>
          </div>
        )}

        <main className="flex-1 min-w-0 overflow-x-hidden px-4 sm:px-8 py-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 bg-white border-t border-[#E8E7E1] z-30 flex items-center justify-around py-2 px-1">
        {MOBILE_NAV.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex flex-col items-center gap-0.5 px-3 py-1 rounded-xl text-[11px]",
                active ? "text-[#171717] font-semibold" : "text-[#777777]"
              )}
            >
              <div className={cn("p-1.5 rounded-xl", active && "bg-[#F6D94C]")}>
                <Icon className="w-4 h-4" />
              </div>
              <span>{item.label}</span>
            </Link>
          );
        })}
        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          className="flex flex-col items-center gap-0.5 px-3 py-1 rounded-xl text-[11px] text-[#777777]"
        >
          <div className="p-1.5">
            <Menu className="w-4 h-4" />
          </div>
          <span>More</span>
        </button>
      </nav>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 bg-black/40 lg:hidden flex justify-end">
          <div className="w-72 bg-white h-full p-5 flex flex-col justify-between overflow-y-auto">
            <div>
              <div className="flex items-center justify-between pb-4 border-b border-[#E8E7E1] mb-4">
                <span className="font-bold">PING Navigation</span>
                <button onClick={() => setMobileMenuOpen(false)} className="p-1 rounded-lg hover:bg-[#F5F4EE]">
                  <X className="w-5 h-5" />
                </button>
              </div>
              <div className="space-y-1">
                {NAV_ITEMS.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setMobileMenuOpen(false)}
                      className={cn(
                        "flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm",
                        pathname === item.href ? "bg-[#F6D94C]/40 font-semibold" : "text-[#555555]"
                      )}
                    >
                      <Icon className="w-4 h-4" />
                      {item.label}
                    </Link>
                  );
                })}
                {isAdmin && (
                  <Link
                    href="/admin"
                    onClick={() => setMobileMenuOpen(false)}
                    className="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm text-[#171717] font-medium"
                  >
                    <ShieldCheck className="w-4 h-4" />
                    Admin Console
                  </Link>
                )}
              </div>
            </div>

            <button
              type="button"
              onClick={async () => {
                await logout();
                router.push("/login");
              }}
              className="mt-6 w-full py-2.5 rounded-xl border border-[#E8E7E1] text-sm font-medium flex items-center justify-center gap-2"
            >
              <LogOut className="w-4 h-4" /> Sign out
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
