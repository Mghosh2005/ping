"use client";

import React, { useState } from "react";
import Link from "next/link";
import { apiRequest, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export default function VerifyEmailPage() {
  const [token, setToken] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [verified, setVerified] = useState(false);

  async function handleVerify(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiRequest("/auth/verify-email", { method: "POST", body: JSON.stringify({ token }) });
      setVerified(true);
      setMsg("Email verified!");
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Verification failed");
    }
  }

  return (
    <div className="min-h-screen bg-[#FAFAF7] flex items-center justify-center p-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle>Verify your email</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {msg && <p className="text-xs p-3 rounded-xl bg-[#F3F2EC]">{msg}</p>}
          {verified ? (
            <Link href="/onboarding">
              <Button className="w-full">Continue to Onboarding</Button>
            </Link>
          ) : (
            <form onSubmit={handleVerify} className="space-y-3">
              <Input value={token} onChange={(e) => setToken(e.target.value)} placeholder="Paste verification token" required />
              <Button type="submit" className="w-full">Verify Email</Button>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
