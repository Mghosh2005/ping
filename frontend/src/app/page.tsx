"use client";

import React, { useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ChevronDown,
  Compass,
  Flame,
  Kanban,
  Lock,
  Mail,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

const FAQS = [
  {
    q: "Does PING ever send cold emails automatically without my approval?",
    a: "Never. Every AI-generated initial email and Day 7 / 14 / 21 follow-up starts as a draft. You must explicitly review and approve a draft before it can be sent or scheduled.",
  },
  {
    q: "Do I need a mutual match to reach out to someone?",
    a: "No. While mutual likes appear in Matches, PING lets you use First Move on any discovered or searched professional right away.",
  },
  {
    q: "Does PING read my Gmail inbox?",
    a: "No. PING requests minimal send-only and identity scopes by default (`gmail.send` and `userinfo.email`) and encrypts OAuth tokens at rest.",
  },
  {
    q: "How does PING calculate compatibility without inventing facts?",
    a: "Our matching engine combines structured comparisons (university, skills, interests, industry, location, extracurriculars) with BGE-small-en-v1.5 semantic embeddings and only cites verified fields from your confirmed profile.",
  },
];

export default function LandingPage() {
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  return (
    <div className="min-h-screen bg-[#FAFAF7] text-[#171717]">
      {/* Sticky Top Navbar */}
      <header className="sticky top-0 z-40 bg-[#FAFAF7]/90 backdrop-blur border-b border-[#E8E7E1]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="w-9 h-9 rounded-xl bg-[#F6D94C] flex items-center justify-center font-bold text-[#171717] text-lg">
              P
            </span>
            <span className="font-bold text-lg tracking-tight">PING</span>
          </Link>

          <nav className="hidden md:flex items-center gap-7 text-sm text-[#555555]">
            <a href="#how-it-works" className="hover:text-[#171717]">How it works</a>
            <a href="#discovery" className="hover:text-[#171717]">Discovery</a>
            <a href="#outreach" className="hover:text-[#171717]">AI Outreach</a>
            <a href="#pipeline" className="hover:text-[#171717]">CRM</a>
            <a href="#security" className="hover:text-[#171717]">Security</a>
            <a href="#faq" className="hover:text-[#171717]">FAQ</a>
          </nav>

          <div className="flex items-center gap-3">
            <Link href="/login" className="text-sm font-medium text-[#171717] hover:underline px-2">
              Log in
            </Link>
            <Link href="/register">
              <Button size="sm">Get Started</Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-8 pt-16 pb-20">
        <div className="grid lg:grid-cols-12 gap-12 items-center">
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            className="lg:col-span-6 space-y-6"
          >
            <Badge variant="yellow" className="px-3 py-1 text-xs">
              <Sparkles className="w-3.5 h-3.5" /> Discover people. Find common ground. Make your first move.
            </Badge>
            <h1 className="text-4xl sm:text-5xl font-bold tracking-tight leading-[1.1] text-[#171717]">
              Your next professional opportunity might begin with one conversation.
            </h1>
            <p className="text-base sm:text-lg text-[#555555] leading-relaxed max-w-xl">
              PING combines swipe-based professional discovery, explainable compatibility matching,
              grounded AI cold email drafting, Gmail &amp; Outlook delivery, and a complete relationship CRM.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link href="/register">
                <Button size="lg">
                  Get Started <ArrowRight className="w-4 h-4" />
                </Button>
              </Link>
              <a href="#preview">
                <Button variant="outline" size="lg">
                  Explore PING
                </Button>
              </a>
            </div>
            <div className="flex flex-wrap items-center gap-5 pt-2 text-xs text-[#777777]">
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-[#248A62]" /> Approval-gated outreach
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-[#248A62]" /> Mutual match optional
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-[#248A62]" /> PyMuPDF resume intelligence
              </span>
            </div>
          </motion.div>

          {/* Product UI Preview */}
          <motion.div
            id="preview"
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.45, delay: 0.1 }}
            className="lg:col-span-6"
          >
            <div className="bg-white border border-[#E8E7E1] rounded-3xl shadow-swipe p-5 sm:p-6 space-y-5">
              <div className="flex items-center justify-between border-b border-[#E8E7E1] pb-4">
                <div className="flex items-center gap-3">
                  <div className="w-12 h-12 rounded-2xl bg-[#F6D94C] flex items-center justify-center font-bold text-[#171717]">
                    ER
                  </div>
                  <div>
                    <div className="font-semibold text-[#171717]">Elena Rostova</div>
                    <div className="text-xs text-[#777777]">Staff ML Engineer · Stripe · Stanford University</div>
                  </div>
                </div>
                <Badge variant="success">94% Compatible</Badge>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1]">
                  <div className="text-[#777777] mb-1">Verified Common Ground</div>
                  <div className="font-medium text-[#171717]">Stanford CS · Python &amp; LLMs · San Francisco</div>
                </div>
                <div className="p-3 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1]">
                  <div className="text-[#777777] mb-1">Relevance Score</div>
                  <div className="font-semibold text-[#171717]">91 / 100 · Target Company</div>
                </div>
              </div>

              <div className="p-4 rounded-2xl bg-[#171717] text-white space-y-2">
                <div className="flex items-center justify-between text-xs text-[#F6D94C] font-medium">
                  <span>AI First Move Draft · Ready for your review</span>
                  <span>Unapproved Draft</span>
                </div>
                <p className="text-xs text-neutral-300 leading-relaxed">
                  &ldquo;Hi Elena, I&apos;m a fellow Stanford CS builder working on Python and LLM developer tools.
                  I&apos;ve been following your ML infrastructure work at Stripe and would love a 15-minute coffee chat...&rdquo;
                </p>
              </div>

              <div className="flex items-center justify-between gap-2 pt-1">
                <span className="text-xs text-[#777777]">Swipe never sends emails automatically</span>
                <div className="flex gap-2">
                  <Link href="/register">
                    <Button size="sm" variant="outline">Save</Button>
                  </Link>
                  <Link href="/register">
                    <Button size="sm">Make First Move</Button>
                  </Link>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* How PING Works */}
      <section id="how-it-works" className="bg-white border-y border-[#E8E7E1] py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-8">
          <div className="max-w-2xl mb-10">
            <Badge variant="outline">How PING works</Badge>
            <h2 className="text-3xl font-bold tracking-tight mt-3">From resume intelligence to booked coffee chats.</h2>
          </div>
          <div className="grid md:grid-cols-4 gap-5">
            {[
              { step: "01", title: "Upload Resume & Goals", desc: "PyMuPDF extracts your experience, education, and skills. Confirm every detail before saving." },
              { step: "02", title: "Discover & Swipe", desc: "Browse compatibility-ranked professionals with transparent shared experiences—or search in natural language." },
              { step: "03", title: "Review & Approve Drafts", desc: "Generate personalized cold outreach grounded strictly in verified profile facts. Edit and approve before sending." },
              { step: "04", title: "Pipeline & Follow-ups", desc: "Track stages from Contacted to Meeting Completed with Day 7/14/21 Reachly follow-up drafts and analytics." },
            ].map((item) => (
              <div key={item.step} className="p-6 rounded-2xl bg-[#FAFAF7] border border-[#E8E7E1]">
                <span className="inline-block px-2.5 py-1 rounded-lg bg-[#F6D94C] text-xs font-bold mb-4">{item.step}</span>
                <h3 className="font-semibold text-base mb-2">{item.title}</h3>
                <p className="text-sm text-[#666666] leading-relaxed">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Feature Deep-Dives */}
      <section id="discovery" className="max-w-7xl mx-auto px-4 sm:px-8 py-16 space-y-10">
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          <div className="p-6 bg-white border border-[#E8E7E1] rounded-2xl shadow-card space-y-3">
            <div className="w-10 h-10 rounded-xl bg-[#F6D94C]/40 flex items-center justify-center">
              <Flame className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-semibold">Bumble-Inspired Discovery</h3>
            <p className="text-sm text-[#666666]">
              Swipe right to like, left to pass, undo anytime, save for later, or hit First Move immediately—even without waiting for a mutual match.
            </p>
          </div>

          <div className="p-6 bg-white border border-[#E8E7E1] rounded-2xl shadow-card space-y-3">
            <div className="w-10 h-10 rounded-xl bg-[#F6D94C]/40 flex items-center justify-center">
              <Compass className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-semibold">Explainable Compatibility</h3>
            <p className="text-sm text-[#666666]">
              Dual scoring for Professional Relevance and Connection Compatibility powered by BGE-small-en-v1.5 embeddings and configurable factor weights.
            </p>
          </div>

          <div id="outreach" className="p-6 bg-white border border-[#E8E7E1] rounded-2xl shadow-card space-y-3">
            <div className="w-10 h-10 rounded-xl bg-[#F6D94C]/40 flex items-center justify-center">
              <Mail className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-semibold">AI Outreach &amp; Gmail/Outlook</h3>
            <p className="text-sm text-[#666666]">
              Generate 10 tailored styles, rewrite selected text, rank your Top-10 outreach targets, and send or schedule via encrypted OAuth.
            </p>
          </div>

          <div id="pipeline" className="p-6 bg-white border border-[#E8E7E1] rounded-2xl shadow-card space-y-3">
            <div className="w-10 h-10 rounded-xl bg-[#F6D94C]/40 flex items-center justify-center">
              <Kanban className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-semibold">11-Stage CRM Pipeline</h3>
            <p className="text-sm text-[#666666]">
              Kanban board and structured table with notes, tags, next actions, and automated Reachly Day 7/14/21 follow-up drafts that stop on reply.
            </p>
          </div>

          <div className="p-6 bg-white border border-[#E8E7E1] rounded-2xl shadow-card space-y-3">
            <div className="w-10 h-10 rounded-xl bg-[#F6D94C]/40 flex items-center justify-center">
              <BarChart3 className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-semibold">Honest Outreach Analytics</h3>
            <p className="text-sm text-[#666666]">
              Real conversion metrics across sends, manually recorded replies, provider-confirmed events, coffee chats, and industry breakdowns.
            </p>
          </div>

          <div id="security" className="p-6 bg-white border border-[#E8E7E1] rounded-2xl shadow-card space-y-3">
            <div className="w-10 h-10 rounded-xl bg-[#248A62]/15 flex items-center justify-center text-[#248A62]">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-semibold">Privacy &amp; Data Ethics</h3>
            <p className="text-sm text-[#666666]">
              No LinkedIn scraping, encrypted OAuth tokens, signed resume access, one-click data export, and instant account deletion.
            </p>
          </div>
        </div>
      </section>

      {/* Security Banner */}
      <section className="max-w-7xl mx-auto px-4 sm:px-8 pb-16">
        <div className="p-8 rounded-3xl bg-[#171717] text-white flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div className="space-y-2 max-w-2xl">
            <div className="flex items-center gap-2 text-[#F6D94C] text-xs font-semibold uppercase tracking-wider">
              <Lock className="w-4 h-4" /> Built for trust
            </div>
            <h3 className="text-2xl font-bold">Zero hallucinations. Zero unauthorized sends.</h3>
            <p className="text-sm text-neutral-300">
              PING never invents mutual alumni, past internships, or fake analytics. All demonstration profiles are clearly labeled synthetic records.
            </p>
          </div>
          <Link href="/register">
            <Button size="lg">Create Free Account</Button>
          </Link>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="max-w-4xl mx-auto px-4 sm:px-8 pb-20">
        <h2 className="text-3xl font-bold tracking-tight text-center mb-8">Frequently asked questions</h2>
        <div className="space-y-3">
          {FAQS.map((item, i) => (
            <div key={item.q} className="bg-white border border-[#E8E7E1] rounded-2xl overflow-hidden">
              <button
                type="button"
                onClick={() => setOpenFaq(openFaq === i ? null : i)}
                className="w-full px-6 py-4 flex items-center justify-between text-left font-semibold text-sm sm:text-base"
              >
                <span>{item.q}</span>
                <ChevronDown className={`w-4 h-4 transition-transform ${openFaq === i ? "rotate-180" : ""}`} />
              </button>
              {openFaq === i && (
                <div className="px-6 pb-4 text-sm text-[#666666] leading-relaxed">{item.a}</div>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Final CTA & Footer */}
      <footer className="border-t border-[#E8E7E1] bg-white py-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <span className="w-8 h-8 rounded-xl bg-[#F6D94C] flex items-center justify-center font-bold text-[#171717]">P</span>
            <span className="font-semibold">PING</span>
            <span className="text-xs text-[#777777]">· Discover people. Find common ground. Make your first move.</span>
          </div>
          <div className="flex items-center gap-5 text-xs text-[#777777]">
            <Link href="/login" className="hover:text-[#171717]">Sign in</Link>
            <Link href="/register" className="hover:text-[#171717]">Register</Link>
            <span className="flex items-center gap-1"><Users className="w-3.5 h-3.5" /> Ethical Professional Directory</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
