"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { apiRequest, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

const registerSchema = z.object({
  full_name: z.string().min(2, "Enter your full name"),
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(8, "Use at least 8 characters"),
});

type RegisterForm = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const router = useRouter();
  const { setSessionToken } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [devToken, setDevToken] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({ resolver: zodResolver(registerSchema) });

  async function onSubmit(data: RegisterForm) {
    setError(null);
    try {
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
      const res = await apiRequest<{
        access_token: string;
        dev_verification_token?: string;
      }>("/auth/register", {
        method: "POST",
        body: JSON.stringify({ ...data, timezone: tz }),
      });
      await setSessionToken(res.access_token);
      if (res.dev_verification_token) {
        setDevToken(res.dev_verification_token);
      } else {
        router.push("/onboarding");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Registration failed");
    }
  }

  async function handleQuickVerifyAndContinue() {
    if (devToken) {
      await apiRequest("/auth/verify-email", {
        method: "POST",
        body: JSON.stringify({ token: devToken }),
      });
    }
    router.push("/onboarding");
  }

  return (
    <div className="min-h-screen bg-[#FAFAF7] flex flex-col items-center justify-center p-4">
      <Link href="/" className="flex items-center gap-2.5 mb-8">
        <span className="w-10 h-10 rounded-xl bg-[#F6D94C] flex items-center justify-center font-bold text-[#171717] text-lg">
          P
        </span>
        <span className="font-bold text-xl tracking-tight">PING</span>
      </Link>

      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle className="text-xl">Create your PING account</CardTitle>
          <p className="text-sm text-[#777777] mt-1">
            Discover people. Find common ground. Make your first move.
          </p>
        </CardHeader>
        <CardContent className="space-y-4">
          {error && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>
          )}

          {devToken ? (
            <div className="space-y-4 p-4 rounded-2xl bg-[#248A62]/10 border border-[#248A62]/30">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#248A62]">
                <CheckCircle2 className="w-4 h-4" /> Account created — verify email
              </div>
              <p className="text-xs text-[#555555]">
                Local dev verification token issued: <code className="bg-white px-1.5 py-0.5 rounded border">{devToken}</code>
              </p>
              <Button onClick={handleQuickVerifyAndContinue} className="w-full">
                Verify Email &amp; Start Onboarding <ArrowRight className="w-4 h-4" />
              </Button>
            </div>
          ) : (
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[#555555]">Full name</label>
                <Input {...register("full_name")} placeholder="Alex Rivera" />
                {errors.full_name && <p className="text-xs text-red-600">{errors.full_name.message}</p>}
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[#555555]">Email</label>
                <Input {...register("email")} type="email" placeholder="alex@stanford.edu" />
                {errors.email && <p className="text-xs text-red-600">{errors.email.message}</p>}
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[#555555]">Password</label>
                <Input {...register("password")} type="password" placeholder="At least 8 characters" />
                {errors.password && <p className="text-xs text-red-600">{errors.password.message}</p>}
              </div>

              <Button type="submit" className="w-full" disabled={isSubmitting}>
                {isSubmitting ? "Creating account..." : "Get Started"} <ArrowRight className="w-4 h-4" />
              </Button>
            </form>
          )}

          <p className="text-center text-xs text-[#777777] pt-2">
            Already have an account?{" "}
            <Link href="/login" className="font-semibold text-[#171717] hover:underline">
              Sign in
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
