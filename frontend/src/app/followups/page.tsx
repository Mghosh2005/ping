"use client";

import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { CalendarClock, Repeat, Sparkles, XCircle } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { apiRequest, ApiError } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import type { FollowupTaskItem } from "@/types/ping";

export default function FollowupsPage() {
  const router = useRouter();
  const [tasks, setTasks] = useState<FollowupTaskItem[]>([]);
  const [rescheduleId, setRescheduleId] = useState<string | null>(null);
  const [rescheduleDate, setRescheduleDate] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  async function loadTasks() {
    const data = await apiRequest<FollowupTaskItem[]>("/followups");
    setTasks(data);
  }

  useEffect(() => {
    loadTasks().catch(() => {});
  }, []);

  async function generateDraft(taskId: string) {
    setStatusMsg(null);
    try {
      const res = await apiRequest<{ draft_id: string }>(`/followups/${taskId}/generate`, { method: "POST" });
      router.push(`/outreach?draft=${res.draft_id}`);
    } catch (err) {
      setStatusMsg(err instanceof ApiError ? err.message : "Could not generate follow-up");
      await loadTasks();
    }
  }

  async function rescheduleTask(taskId: string) {
    if (!rescheduleDate) return;
    await apiRequest(`/followups/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify({ due_at: new Date(rescheduleDate).toISOString() }),
    });
    setRescheduleId(null);
    setRescheduleDate("");
    setStatusMsg("Follow-up rescheduled.");
    await loadTasks();
  }

  async function dismissTask(taskId: string) {
    await apiRequest(`/followups/${taskId}/dismiss`, { method: "POST" });
    await loadTasks();
  }

  return (
    <AppShell
      title="Follow-ups"
      subtitle="Reachly Day 7, Day 14, and Day 21 follow-up sequence — generates drafts for approval, never auto-sends."
    >
      <div className="space-y-4">
        {statusMsg && (
          <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">{statusMsg}</div>
        )}

        {tasks.length === 0 ? (
          <Card>
            <CardContent className="py-12 text-center space-y-2">
              <Repeat className="w-8 h-8 mx-auto text-[#F6D94C]" />
              <h3 className="text-base font-semibold">No follow-up tasks scheduled yet</h3>
              <p className="text-xs text-[#777777]">
                Once you send an approved initial outreach email, Day 7, 14, and 21 follow-up steps appear here automatically.
              </p>
            </CardContent>
          </Card>
        ) : (
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {tasks.map((t) => (
              <Card key={t.id}>
                <CardContent className="pt-5 space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="font-semibold text-sm">{t.professional_name}</div>
                      <div className="text-xs text-[#666666]">{t.professional_role} · {t.professional_company}</div>
                    </div>
                    <Badge variant="yellow">Day {t.day_offset}</Badge>
                  </div>

                  <div className="flex items-center justify-between text-xs text-[#777777]">
                    <span>Due {formatDate(t.due_at)}</span>
                    <Badge variant={t.status === "stopped" ? "outline" : t.status === "drafted" ? "success" : "default"}>
                      {t.status}{t.stop_reason ? ` (${t.stop_reason})` : ""}
                    </Badge>
                  </div>

                  {rescheduleId === t.id && (
                    <div className="flex gap-2 items-center">
                      <input
                        type="date"
                        value={rescheduleDate}
                        onChange={(e) => setRescheduleDate(e.target.value)}
                        className="h-8 px-2 rounded-xl border border-[#E8E7E1] text-xs flex-1"
                      />
                      <Button size="sm" onClick={() => rescheduleTask(t.id)}>Save</Button>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    {t.status === "pending" && (
                      <>
                        <Button size="sm" className="flex-1" onClick={() => generateDraft(t.id)}>
                          <Sparkles className="w-3.5 h-3.5" /> Generate Draft
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setRescheduleId(rescheduleId === t.id ? null : t.id)}
                          title="Reschedule"
                        >
                          <CalendarClock className="w-3.5 h-3.5" />
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => dismissTask(t.id)} title="Dismiss">
                          <XCircle className="w-3.5 h-3.5" />
                        </Button>
                      </>
                    )}
                    {t.status === "drafted" && t.draft_id && (
                      <Button size="sm" variant="outline" className="w-full" onClick={() => router.push(`/outreach?draft=${t.draft_id}`)}>
                        Review &amp; Approve Draft
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
