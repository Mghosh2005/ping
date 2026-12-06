"use client";

import React, { useState } from "react";
import Link from "next/link";
import { apiRequest, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const [step, setStep] = useState<"request" | "reset" | "done">("request");

  async function requestReset(e: React.FormEvent) {
    e.preventDefault();
    setStatus(null);
    try {
      const res = await apiRequest<{ message: string; dev_reset_token?: string }>("/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      if (res.dev_reset_token) setToken(res.dev_reset_token);
      setStatus(res.message);
      setStep("reset");
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Failed to request reset");
    }
  }

  async function submitReset(e: React.FormEvent) {
    e.preventDefault();
    setStatus(null);
    try {
      await apiRequest("/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({ token, new_password: newPassword }),
      });
      setStep("done");
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Reset failed");
    }
  }

  return (
    <div className="min-h-screen bg-[#FAFAF7] flex items-center justify-center p-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle>Reset your password</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {status && <p className="text-xs p-3 rounded-xl bg-[#F3F2EC]">{status}</p>}

          {step === "request" && (
            <form onSubmit={requestReset} className="space-y-3">
              <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
              <Button type="submit" className="w-full">Send Reset Token</Button>
            </form>
          )}

          {step === "reset" && (
            <form onSubmit={submitReset} className="space-y-3">
              <Input required value={token} onChange={(e) => setToken(e.target.value)} placeholder="Reset token" />
              <Input type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="New password (8+ chars)" />
              <Button type="submit" className="w-full">Update Password</Button>
            </form>
          )}

          {step === "done" && (
            <div className="space-y-3 text-sm">
              <p className="text-[#248A62] font-medium">Password updated successfully.</p>
              <Link href="/login">
                <Button className="w-full">Return to Login</Button>
              </Link>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
