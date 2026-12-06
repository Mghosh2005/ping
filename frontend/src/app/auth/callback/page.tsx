"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "@/components/auth-provider";

function CallbackHandler() {
  const router = useRouter();
  const params = useSearchParams();
  const { setSessionToken } = useAuth();
  const [msg, setMsg] = useState("Completing sign-in...");

  useEffect(() => {
    const token = params.get("token");
    const onboardingDone = params.get("onboarding") === "true";
    if (!token) {
      setMsg("Missing authentication token.");
      return;
    }
    setSessionToken(token).then(() => {
      router.replace(onboardingDone ? "/overview" : "/onboarding");
    });
  }, [params, setSessionToken, router]);

  return (
    <div className="min-h-screen bg-[#FAFAF7] flex items-center justify-center p-4 text-sm text-[#555555]">
      {msg}
    </div>
  );
}

export default function AuthCallbackPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-[#777777]">Completing sign-in...</div>}>
      <CallbackHandler />
    </Suspense>
  );
}
