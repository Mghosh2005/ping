"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Info } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { apiRequest } from "@/lib/api";

interface OverviewResponse {
  kpis: Record<string, number>;
  event_provenance: {
    provider_confirmed_sends: number;
    manual_user_recorded_replies: number;
    note: string;
  };
}

interface TrendsResponse {
  weekly_outreach: Array<{ week: string; drafts: number; sent: number; replies: number; meetings: number }>;
  pipeline_conversion: Array<{ stage: string; count: number }>;
  industry_breakdown: Array<{ industry: string; count: number }>;
  outreach_status: Array<{ status: string; count: number }>;
  reply_rate_series: Array<{ week: string; reply_rate: number }>;
}

const CHART_COLORS = ["#171717", "#F6D94C", "#248A62", "#6366F1", "#EC4899", "#F97316"];

export default function AnalyticsPage() {
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [trends, setTrends] = useState<TrendsResponse | null>(null);

  useEffect(() => {
    apiRequest<OverviewResponse>("/analytics/overview").then(setOverview).catch(() => {});
    apiRequest<TrendsResponse>("/analytics/trends").then(setTrends).catch(() => {});
  }, []);

  const k = overview?.kpis || {};
  const kpiCards = [
    { label: "Discovered Professionals", value: k.discovered_professionals ?? 0 },
    { label: "Saved Professionals", value: k.saved_professionals ?? 0 },
    { label: "Mutual Matches", value: k.matches ?? 0 },
    { label: "Drafted Emails", value: k.drafted_emails ?? 0 },
    { label: "Sent Emails", value: k.sent_emails ?? 0 },
    { label: "Recorded Replies", value: k.recorded_replies ?? 0 },
    { label: "Positive Replies", value: k.positive_replies ?? 0 },
    { label: "Meetings Booked", value: k.meetings_booked ?? 0 },
    { label: "Pending Follow-ups", value: k.pending_followups ?? 0 },
  ];

  return (
    <AppShell title="Analytics" subtitle="Real outreach metrics — zero fabricated numbers.">
      <div className="space-y-6">
        {overview?.event_provenance && (
          <div className="p-4 rounded-2xl bg-white border border-[#E8E7E1] flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-2 text-[#555555]">
              <Info className="w-4 h-4 text-[#171717] shrink-0" />
              <span>{overview.event_provenance.note}</span>
            </div>
            <div className="flex gap-4 font-semibold">
              <span>Provider-confirmed sends: {overview.event_provenance.provider_confirmed_sends}</span>
              <span>Manually recorded replies: {overview.event_provenance.manual_user_recorded_replies}</span>
            </div>
          </div>
        )}

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
          {kpiCards.map((item) => (
            <Card key={item.label}>
              <CardContent className="pt-5">
                <div className="text-xs text-[#777777]">{item.label}</div>
                <div className="text-2xl font-bold mt-1">{item.value}</div>
              </CardContent>
            </Card>
          ))}
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Weekly Outreach &amp; Meetings</CardTitle>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trends?.weekly_outreach || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E8E7E1" />
                  <XAxis dataKey="week" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="drafts" fill="#E8E7E1" name="Drafts" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="sent" fill="#171717" name="Sent" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="replies" fill="#248A62" name="Replies" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="meetings" fill="#F6D94C" name="Meetings" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Reply Rate Trend (%)</CardTitle>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trends?.reply_rate_series || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E8E7E1" />
                  <XAxis dataKey="week" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="reply_rate" stroke="#248A62" strokeWidth={2.5} name="Reply Rate %" />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Pipeline Conversion</CardTitle>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trends?.pipeline_conversion || []} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#E8E7E1" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                  <YAxis dataKey="stage" type="category" width={120} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#F6D94C" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Industry Breakdown</CardTitle>
            </CardHeader>
            <CardContent className="h-72">
              {(trends?.industry_breakdown || []).length === 0 ? (
                <div className="h-full flex items-center justify-center text-xs text-[#777777]">
                  Add contacts to your CRM pipeline to see industry breakdown.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={trends?.industry_breakdown || []} dataKey="count" nameKey="industry" cx="50%" cy="50%" outerRadius={90} label>
                      {(trends?.industry_breakdown || []).map((entry, idx) => (
                        <Cell key={entry.industry} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle className="text-sm">Outreach Draft &amp; Delivery Status Breakdown</CardTitle>
            </CardHeader>
            <CardContent className="h-64">
              {(trends?.outreach_status || []).length === 0 ? (
                <div className="h-full flex items-center justify-center text-xs text-[#777777]">
                  Generate your first outreach draft to track status distribution.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={trends?.outreach_status || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E8E7E1" />
                    <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#171717" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
