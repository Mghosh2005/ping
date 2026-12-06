"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Building2, GraduationCap, MapPin, ShieldAlert } from "lucide-react";
import { apiRequest, ApiError } from "@/lib/api";
import { getInitials } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

interface PublicProfile {
  full_name: string;
  headline: string;
  current_company: string;
  designation: string;
  university: string;
  degree: string;
  graduation_year: number | null;
  current_location: string;
  career_objectives: string;
  skills: string[];
  interests: string[];
  projects: Array<{ name?: string; summary?: string }>;
}

export default function PublicProfilePage() {
  const params = useParams<{ slug: string }>();
  const [profile, setProfile] = useState<PublicProfile | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params?.slug) return;
    apiRequest<PublicProfile>(`/profile/public/${params.slug}`)
      .then(setProfile)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Profile unavailable"));
  }, [params?.slug]);

  return (
    <div className="min-h-screen bg-[#FAFAF7] text-[#171717] py-12 px-4">
      <div className="max-w-2xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2">
            <span className="w-8 h-8 rounded-xl bg-[#F6D94C] flex items-center justify-center font-bold">P</span>
            <span className="font-bold">PING</span>
          </Link>
          <Link href="/register"><Button size="sm">Join PING</Button></Link>
        </div>

        {error ? (
          <div className="bg-white border border-[#E8E7E1] rounded-3xl p-8 text-center space-y-2">
            <ShieldAlert className="w-8 h-8 mx-auto text-[#777777]" />
            <div className="font-semibold">{error}</div>
          </div>
        ) : !profile ? (
          <div className="bg-white border border-[#E8E7E1] rounded-3xl p-8 text-center text-sm text-[#777777]">
            Loading public profile...
          </div>
        ) : (
          <div className="bg-white border border-[#E8E7E1] rounded-3xl shadow-card p-6 sm:p-8 space-y-5">
            <div className="flex items-center gap-4">
              <div className="w-16 h-16 rounded-2xl bg-[#F6D94C] flex items-center justify-center text-xl font-bold">
                {getInitials(profile.full_name)}
              </div>
              <div>
                <h1 className="text-2xl font-bold">{profile.full_name}</h1>
                <p className="text-sm text-[#555555]">{profile.headline}</p>
              </div>
            </div>

            <div className="grid sm:grid-cols-3 gap-2.5 text-xs text-[#555555]">
              {profile.current_company && (
                <div className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] flex items-center gap-2">
                  <Building2 className="w-4 h-4 shrink-0" /> {profile.designation} · {profile.current_company}
                </div>
              )}
              {profile.university && (
                <div className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] flex items-center gap-2">
                  <GraduationCap className="w-4 h-4 shrink-0" /> {profile.university}
                </div>
              )}
              {profile.current_location && (
                <div className="p-3 rounded-xl bg-[#FAFAF7] border border-[#E8E7E1] flex items-center gap-2">
                  <MapPin className="w-4 h-4 shrink-0" /> {profile.current_location}
                </div>
              )}
            </div>

            {profile.career_objectives && (
              <div>
                <div className="text-xs font-semibold mb-1">Career Objectives</div>
                <p className="text-sm text-[#444444]">{profile.career_objectives}</p>
              </div>
            )}

            <div className="flex flex-wrap gap-1.5">
              {profile.skills.map((s) => <Badge key={s}>{s}</Badge>)}
              {profile.interests.map((i) => <Badge key={i} variant="yellow">{i}</Badge>)}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
