"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Calendar, Compass, Flame, Kanban, Mail, Repeat, Sparkles } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { apiRequest } from "@/lib/api";
import type { CalendarEventItem, FollowupTaskItem, OutreachDraft } from "@/types/ping";

interface AnalyticsOverview {
  kpis: {
    discovered_professionals: number;
    saved_professionals: number;
    matches: number;
    drafted_emails: number;
    sent_emails: number;
    recorded_replies: number;
    meetings_booked: number;
    pending_followups: number;
    reply_rate_percent: number;
  };
}

export default function OverviewPage() {
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [drafts, setDrafts] = useState<OutreachDraft[]>([]);
  const [followups, setFollowups] = useState<FollowupTaskItem[]>([]);
  const [events, setEvents] = useState<CalendarEventItem[]>([]);

  useEffect(() => {
    apiRequest<AnalyticsOverview>("/analytics/overview").then(setOverview).catch(() => {});
    apiRequest<OutreachDraft[]>("/outreach/drafts").then((d) => setDrafts(d.slice(0, 4))).catch(() => {});
    apiRequest<FollowupTaskItem[]>("/followups?status=pending").then((f) => setFollowups(f.slice(0, 4))).catch(() => {});
    apiRequest<{ events: CalendarEventItem[] }>("/calendar/events").then((c) => setEvents(c.events.slice(0, 4))).catch(() => {});
  }, []);

  const k = overview?.kpis;

  return (
    <AppShell
      title="Overview"
      subtitle="Your networking command center — discovery, outreach, follow-ups, and meetings."
      actions={
        <Link href="/discover">
          <Button size="sm">
            <Flame className="w-4 h-4" /> Start Swiping
          </Button>
        </Link>
      }
    >
      <div className="space-y-6">
        {/* KPI Strip */}
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          {[
            { label: "Discovered", value: k?.discovered_professionals ?? 0, href: "/discover" },
            { label: "Matches", value: k?.matches ?? 0, href: "/matches" },
            { label: "Drafts", value: k?.drafted_emails ?? 0, href: "/outreach" },
            { label: "Sent Emails", value: k?.sent_emails ?? 0, href: "/analytics" },
            { label: "Coffee Chats", value: k?.meetings_booked ?? 0, href: "/calendar" },
          ].map((stat) => (
            <Link key={stat.label} href={stat.href}>
              <Card className="hover:border-[#F6D94C] transition cursor-pointer">
                <CardContent className="pt-5">
                  <div className="text-xs text-[#777777]">{stat.label}</div>
                  <div className="text-2xl font-bold mt-1">{stat.value}</div>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>

        {/* Quick Action Workflows */}
        <div className="grid md:grid-cols-3 gap-4">
          <Card className="bg-[#171717] text-white border-[#171717]">
            <CardContent className="pt-6 space-y-3">
              <Badge variant="yellow"><Sparkles className="w-3 h-3" /> Top-10 Workflow</Badge>
              <h3 className="text-lg font-semibold">Generate Top-10 AI Drafts</h3>
              <p className="text-xs text-neutral-300">
                Rank your highest-compatibility professionals and generate grounded drafts ready for your approval.
              </p>
              <Link href="/outreach" className="inline-block">
                <Button size="sm">Open AI Outreach <ArrowRight className="w-3.5 h-3.5" /></Button>
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="pt-6 space-y-3">
              <Badge variant="outline"><Compass className="w-3 h-3" /> Natural Language Explore</Badge>
              <h3 className="text-lg font-semibold">Search 20,000+ Directory</h3>
              <p className="text-xs text-[#666666]">
                Filter by company, university, skills, or type plain English queries to find exact professionals.
              </p>
              <Link href="/explore" className="inline-block">
                <Button size="sm" variant="outline">Explore Directory <ArrowRight className="w-3.5 h-3.5" /></Button>
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="pt-6 space-y-3">
              <Badge variant="outline"><Kanban className="w-3 h-3" /> Relationship CRM</Badge>
              <h3 className="text-lg font-semibold">Track Every Conversation</h3>
              <p className="text-xs text-[#666666]">
                Manage 11 relationship stages, notes, replies, and Reachly Day 7/14/21 follow-ups.
              </p>
              <Link href="/pipeline" className="inline-block">
                <Button size="sm" variant="outline">Open Pipeline <ArrowRight className="w-3.5 h-3.5" /></Button>
              </Link>
            </CardContent>
          </Card>
        </div>

        {/* Recent Drafts / Follow-ups / Meetings */}
        <div className="grid lg:grid-cols-3 gap-6">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="flex items-center gap-2 text-sm"><Mail className="w-4 h-4" /> Recent Drafts</CardTitle>
              <Link href="/outreach" className="text-xs text-[#777777] hover:text-[#171717]">View all</Link>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {drafts.length === 0 ? (
                <p className="text-xs text-[#777777] py-4">No outreach drafts yet. Use First Move in Discover or Explore.</p>
              ) : (
                drafts.map((d) => (
                  <Link key={d.id} href={`/outreach?draft=${d.id}`} className="block p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] hover:border-[#F6D94C]">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold truncate">{d.professional_name || "Recipient"}</span>
                      <Badge variant={d.status === "sent" ? "success" : d.is_approved ? "yellow" : "outline"}>{d.status}</Badge>
                    </div>
                    <div className="text-xs text-[#666666] truncate mt-1">{d.subject}</div>
                  </Link>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="flex items-center gap-2 text-sm"><Repeat className="w-4 h-4" /> Pending Follow-ups</CardTitle>
              <Link href="/followups" className="text-xs text-[#777777] hover:text-[#171717]">Manage</Link>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {followups.length === 0 ? (
                <p className="text-xs text-[#777777] py-4">No pending follow-up tasks. They schedule automatically after initial sends.</p>
              ) : (
                followups.map((f) => (
                  <div key={f.id} className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1]">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold">{f.professional_name}</span>
                      <Badge variant="yellow">Day {f.day_offset}</Badge>
                    </div>
                    <div className="text-[11px] text-[#777777] mt-1">{f.professional_company} · {f.contact_stage}</div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="flex items-center gap-2 text-sm"><Calendar className="w-4 h-4" /> Upcoming Coffee Chats</CardTitle>
              <Link href="/calendar" className="text-xs text-[#777777] hover:text-[#171717]">Calendar</Link>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {events.length === 0 ? (
                <p className="text-xs text-[#777777] py-4">No coffee chats booked yet.</p>
              ) : (
                events.map((ev) => (
                  <div key={ev.id} className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1]">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold truncate">{ev.title}</span>
                      <Badge variant={ev.status === "Confirmed" ? "success" : "outline"}>{ev.status}</Badge>
                    </div>
                    <div className="text-[11px] text-[#777777] mt-1">{new Date(ev.start_time).toLocaleString()}</div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
