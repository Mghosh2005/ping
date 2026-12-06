"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion, PanInfo, useMotionValue, useTransform } from "framer-motion";
import {
  Bookmark,
  Building2,
  GraduationCap,
  Heart,
  Info,
  MapPin,
  RotateCcw,
  Send,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { apiRequest } from "@/lib/api";
import { getInitials } from "@/lib/utils";
import type { ProfessionalCard } from "@/types/ping";

export default function DiscoverPage() {
  const router = useRouter();
  const [cards, setCards] = useState<ProfessionalCard[]>([]);
  const [savedList, setSavedList] = useState<ProfessionalCard[]>([]);
  const [savedDrawerOpen, setSavedDrawerOpen] = useState(false);
  const [history, setHistory] = useState<ProfessionalCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [matchBanner, setMatchBanner] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [busy, setBusy] = useState(false);

  const dragX = useMotionValue(0);
  const likeOpacity = useTransform(dragX, [40, 120], [0, 1]);
  const passOpacity = useTransform(dragX, [-120, -40], [1, 0]);
  const rotate = useTransform(dragX, [-200, 200], [-8, 8]);

  const loadFeed = useCallback(async () => {
    setLoading(true);
    try {
      const [res, saved] = await Promise.all([
        apiRequest<{ cards: ProfessionalCard[] }>("/discovery/feed?limit=20"),
        apiRequest<ProfessionalCard[]>("/saved-professionals"),
      ]);
      setCards(res.cards);
      setSavedList(saved);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadFeed();
  }, [loadFeed]);

  const current = cards[0] || null;

  const handleSwipe = useCallback(
    async (action: "like" | "pass") => {
      if (!current || busy) return;
      setBusy(true);
      setExpanded(false);
      setMatchBanner(null);
      const swipedCard = current;
      dragX.set(0);
      setCards((prev) => prev.slice(1));
      setHistory((prev) => [swipedCard, ...prev]);

      try {
        const res = await apiRequest<{ matched: boolean }>("/swipes", {
          method: "POST",
          body: JSON.stringify({ professional_id: swipedCard.id, action }),
        });
        if (res.matched) {
          setMatchBanner(`Mutual match with ${swipedCard.full_name}! Visit Matches or send a First Move anytime.`);
        }
      } catch {
        setCards((prev) => [swipedCard, ...prev]);
      } finally {
        setBusy(false);
      }
    },
    [current, busy, dragX]
  );

  const handleUndo = useCallback(async () => {
    const last = history[0];
    if (!last || busy) return;
    setBusy(true);
    try {
      await apiRequest(`/swipes/${last.id}`, { method: "DELETE" });
      setHistory((prev) => prev.slice(1));
      setCards((prev) => [last, ...prev]);
      setMatchBanner(null);
    } finally {
      setBusy(false);
    }
  }, [history, busy]);

  async function handleSave() {
    if (!current) return;
    await apiRequest("/saved-professionals", {
      method: "POST",
      body: JSON.stringify({ professional_id: current.id }),
    });
    setCards((prev) => prev.map((c, idx) => (idx === 0 ? { ...c, is_saved: true } : c)));
    const updatedSaved = await apiRequest<ProfessionalCard[]>("/saved-professionals");
    setSavedList(updatedSaved);
  }

  async function handleUnsave(profId: string) {
    await apiRequest(`/saved-professionals/${profId}`, { method: "DELETE" });
    setSavedList((prev) => prev.filter((p) => p.id !== profId));
  }

  async function handleFirstMove(profId: string) {
    if (busy) return;
    setBusy(true);
    try {
      const draft = await apiRequest<{ id: string }>("/outreach/generate", {
        method: "POST",
        body: JSON.stringify({
          professional_id: profId,
          style: "coffee_chat",
          cta: "15-minute coffee chat",
        }),
      });
      router.push(`/outreach?draft=${draft.id}`);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        handleSwipe("pass");
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        handleSwipe("like");
      } else if (e.key === "z" || e.key === "Z") {
        e.preventDefault();
        handleUndo();
      } else if (e.key === " ") {
        e.preventDefault();
        setExpanded((v) => !v);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleSwipe, handleUndo]);

  function onDragEnd(_event: MouseEvent | TouchEvent | PointerEvent, info: PanInfo) {
    if (info.offset.x > 110) {
      handleSwipe("like");
    } else if (info.offset.x < -110) {
      handleSwipe("pass");
    }
  }

  return (
    <AppShell
      title="Discover"
      subtitle="Swipe right to like, left to pass, or make your First Move directly — swiping never sends emails."
      actions={
        <Button size="sm" variant="outline" onClick={() => setSavedDrawerOpen(true)}>
          <Bookmark className="w-3.5 h-3.5" /> Saved ({savedList.length})
        </Button>
      }
    >
      <div className="max-w-lg mx-auto space-y-4">
        {matchBanner && (
          <div className="p-3.5 rounded-2xl bg-[#F6D94C]/40 border border-[#F6D94C] text-xs font-medium flex items-center justify-between gap-3">
            <span>{matchBanner}</span>
            <Button size="sm" variant="secondary" onClick={() => router.push("/matches")}>
              View Matches
            </Button>
          </div>
        )}

        <div className="relative min-h-[520px] flex items-center justify-center">
          {loading ? (
            <div className="w-full bg-white border border-[#E8E7E1] rounded-3xl p-8 space-y-4 animate-pulse">
              <div className="flex items-center gap-4">
                <div className="w-16 h-16 rounded-2xl bg-[#EFECE3]" />
                <div className="space-y-2 flex-1">
                  <div className="h-4 bg-[#EFECE3] rounded w-1/2" />
                  <div className="h-3 bg-[#EFECE3] rounded w-2/3" />
                </div>
              </div>
              <div className="h-24 bg-[#FAFAF7] rounded-2xl" />
            </div>
          ) : !current ? (
            <div className="bg-white border border-[#E8E7E1] rounded-3xl p-8 text-center space-y-4 w-full">
              <Sparkles className="w-8 h-8 mx-auto text-[#F6D94C]" />
              <h3 className="text-lg font-bold">You&apos;re all caught up!</h3>
              <p className="text-sm text-[#777777]">Refresh the feed or explore the full directory with custom filters.</p>
              <div className="flex justify-center gap-2">
                <Button onClick={loadFeed}>Reload Feed</Button>
                <Button variant="outline" onClick={() => router.push("/explore")}>Explore Directory</Button>
              </div>
            </div>
          ) : (
            <div className="relative w-full">
              {cards[1] && (
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-x-3 -bottom-3 top-3 bg-[#F3F2EC] border border-[#E8E7E1] rounded-3xl opacity-80"
                />
              )}
              <AnimatePresence mode="wait">
                <motion.div
                  key={current.id}
                  style={{ x: dragX, rotate }}
                  drag="x"
                  dragConstraints={{ left: 0, right: 0 }}
                  onDragEnd={onDragEnd}
                  initial={{ opacity: 0, scale: 0.96, y: 12 }}
                  animate={{ opacity: 1, scale: 1, y: 0 }}
                  exit={{ opacity: 0, scale: 0.94 }}
                  transition={{ duration: 0.2 }}
                  className="relative w-full bg-white border border-[#E8E7E1] rounded-3xl shadow-swipe p-6 space-y-5 cursor-grab active:cursor-grabbing select-none"
                >
                {/* Drag Indicators */}
                <motion.div
                  style={{ opacity: likeOpacity }}
                  className="pointer-events-none absolute top-5 left-5 px-3 py-1 rounded-xl border-2 border-[#248A62] text-[#248A62] font-bold text-sm -rotate-12 bg-white/90"
                >
                  LIKE
                </motion.div>
                <motion.div
                  style={{ opacity: passOpacity }}
                  className="pointer-events-none absolute top-5 right-5 px-3 py-1 rounded-xl border-2 border-red-600 text-red-600 font-bold text-sm rotate-12 bg-white/90"
                >
                  PASS
                </motion.div>

                {/* Header */}
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3.5">
                    <div className="w-16 h-16 rounded-2xl bg-[#F6D94C] flex items-center justify-center text-xl font-bold text-[#171717]">
                      {getInitials(current.full_name)}
                    </div>
                    <div>
                      <h2 className="text-xl font-bold tracking-tight">{current.full_name}</h2>
                      <p className="text-sm text-[#555555] font-medium">{current.role}</p>
                      <p className="text-xs text-[#777777] flex items-center gap-1 mt-0.5">
                        <Building2 className="w-3.5 h-3.5" /> {current.company}
                      </p>
                    </div>
                  </div>
                  <div className="text-right">
                    <Badge variant="success" className="text-xs font-semibold">
                      {current.compatibility_score ?? 0}% Match
                    </Badge>
                    {current.is_synthetic && (
                      <div className="text-[10px] text-[#777777] mt-1">Synthetic Demo</div>
                    )}
                  </div>
                </div>

                {/* Location & University */}
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="p-3 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] flex items-center gap-2">
                    <GraduationCap className="w-4 h-4 text-[#777777] shrink-0" />
                    <span className="truncate">{current.university || "University N/A"}</span>
                  </div>
                  <div className="p-3 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] flex items-center gap-2">
                    <MapPin className="w-4 h-4 text-[#777777] shrink-0" />
                    <span className="truncate">{current.location || "Remote"}</span>
                  </div>
                </div>

                {/* Why PING recommends */}
                <div className="p-4 rounded-2xl bg-[#F6D94C]/20 border border-[#F6D94C]/60 space-y-1.5">
                  <div className="text-xs font-semibold flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5" /> Why PING recommends {current.full_name.split(" ")[0]}
                  </div>
                  <div className="text-xs text-[#333333]">{current.why_recommended}</div>
                  {current.reasons.length > 1 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {current.reasons.slice(0, 3).map((r) => (
                        <Badge key={r} variant="outline" className="bg-white/80 text-[11px]">{r}</Badge>
                      ))}
                    </div>
                  )}
                </div>

                {/* Skills & Interests */}
                <div className="space-y-2">
                  <div className="flex flex-wrap gap-1.5">
                    {current.skills.map((s) => (
                      <Badge key={s} variant="default">{s}</Badge>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {current.interests.map((i) => (
                      <Badge key={i} variant="outline">{i}</Badge>
                    ))}
                  </div>
                </div>

                {/* Expandable Full Profile */}
                <button
                  type="button"
                  onClick={() => setExpanded((v) => !v)}
                  className="text-xs font-medium text-[#555555] hover:text-[#171717] inline-flex items-center gap-1"
                >
                  <Info className="w-3.5 h-3.5" /> {expanded ? "Hide full profile" : "Tap for full profile & score breakdown"}
                </button>

                {expanded && (
                  <div className="p-3.5 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2 text-xs text-[#555555]">
                    <p>{current.biography}</p>
                    <div className="font-medium text-[#171717]">
                      Relevance: {current.relevance_score}% · Experience: {current.experience_years} yrs · Source: {current.source_label}
                    </div>
                  </div>
                )}

                {/* Action Dock */}
                <div className="flex items-center justify-between gap-2 pt-2 border-t border-[#E8E7E1]">
                  <button
                    type="button"
                    onClick={handleUndo}
                    disabled={history.length === 0 || busy}
                    title="Undo (Z)"
                    aria-label="Undo last swipe"
                    className="w-11 h-11 rounded-2xl border border-[#E8E7E1] flex items-center justify-center hover:bg-[#FAFAF7] disabled:opacity-40"
                  >
                    <RotateCcw className="w-4 h-4" />
                  </button>

                  <button
                    type="button"
                    onClick={() => handleSwipe("pass")}
                    disabled={busy}
                    title="Pass (Left Arrow)"
                    aria-label="Pass"
                    className="w-14 h-14 rounded-full border border-[#E8E7E1] bg-white hover:bg-red-50 hover:border-red-200 text-red-600 flex items-center justify-center shadow-sm transition"
                  >
                    <X className="w-6 h-6" />
                  </button>

                  <Button
                    size="sm"
                    variant={current.is_saved ? "success" : "outline"}
                    onClick={handleSave}
                  >
                    <Bookmark className="w-4 h-4" /> {current.is_saved ? "Saved" : "Save"}
                  </Button>

                  <button
                    type="button"
                    onClick={() => handleSwipe("like")}
                    disabled={busy}
                    title="Like (Right Arrow)"
                    aria-label="Like"
                    className="w-14 h-14 rounded-full bg-[#F6D94C] hover:bg-[#ebd043] text-[#171717] flex items-center justify-center shadow-sm transition"
                  >
                    <Heart className="w-6 h-6" />
                  </button>

                  <Button size="sm" variant="secondary" onClick={() => handleFirstMove(current.id)} disabled={busy}>
                    <Send className="w-3.5 h-3.5" /> First Move
                  </Button>
                </div>
              </motion.div>
            </AnimatePresence>
            </div>
          )}
        </div>

        <p className="text-center text-[11px] text-[#777777]">
          Keyboard shortcuts: ← Pass · → Like · Space Profile · Z Undo
        </p>
      </div>

      {/* Saved Professionals Drawer */}
      {savedDrawerOpen && (
        <div className="fixed inset-0 z-50 bg-black/40 flex justify-end">
          <div className="bg-white w-full max-w-md h-full p-6 overflow-y-auto space-y-4">
            <div className="flex items-center justify-between border-b border-[#E8E7E1] pb-3">
              <h3 className="font-bold">Saved Professionals ({savedList.length})</h3>
              <button onClick={() => setSavedDrawerOpen(false)}><X className="w-5 h-5" /></button>
            </div>
            {savedList.length === 0 ? (
              <p className="text-xs text-[#777777] py-8 text-center">No saved professionals yet.</p>
            ) : (
              savedList.map((p) => (
                <div key={p.id} className="p-3.5 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1] space-y-2">
                  <div className="flex items-start justify-between">
                    <div>
                      <div className="font-semibold text-sm">{p.full_name}</div>
                      <div className="text-xs text-[#666666]">{p.role} · {p.company}</div>
                    </div>
                    <Badge variant="success">{p.compatibility_score ?? 0}%</Badge>
                  </div>
                  <div className="flex gap-2">
                    <Button size="sm" className="flex-1" onClick={() => handleFirstMove(p.id)}>
                      <Send className="w-3.5 h-3.5" /> First Move
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => handleUnsave(p.id)}>
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}
