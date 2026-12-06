"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowRight, Mail, Lock } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { apiRequest, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type LoginForm = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const router = useRouter();
  const { setSessionToken } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [googleConfigured, setGoogleConfigured] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });

  useEffect(() => {
    apiRequest<{ google_oauth_configured: boolean }>("/auth/providers")
      .then((res) => setGoogleConfigured(res.google_oauth_configured))
      .catch(() => {});
  }, []);

  async function onSubmit(data: LoginForm) {
    setError(null);
    try {
      const res = await apiRequest<{
        access_token: string;
        user: { onboarding_completed: boolean };
      }>("/auth/login", {
        method: "POST",
        body: JSON.stringify(data),
      });
      await setSessionToken(res.access_token);
      router.push(res.user.onboarding_completed ? "/overview" : "/onboarding");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sign in");
    }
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
          <CardTitle className="text-xl">Welcome back</CardTitle>
          <p className="text-sm text-[#777777] mt-1">Sign in to continue your networking &amp; outreach.</p>
        </CardHeader>
        <CardContent className="space-y-4">
          {error && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[#555555]">Email</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-[#999999] absolute left-3 top-3" />
                <Input {...register("email")} type="email" placeholder="you@university.edu" className="pl-9" />
              </div>
              {errors.email && <p className="text-xs text-red-600">{errors.email.message}</p>}
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label className="text-xs font-medium text-[#555555]">Password</label>
                <Link href="/forgot-password" className="text-xs text-[#777777] hover:text-[#171717]">
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <Lock className="w-4 h-4 text-[#999999] absolute left-3 top-3" />
                <Input {...register("password")} type="password" placeholder="••••••••" className="pl-9" />
              </div>
              {errors.password && <p className="text-xs text-red-600">{errors.password.message}</p>}
            </div>

            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? "Signing in..." : "Sign in"} <ArrowRight className="w-4 h-4" />
            </Button>
          </form>

          {googleConfigured && (
            <div className="pt-2 border-t border-[#E8E7E1]">
              <Button
                type="button"
                variant="outline"
                className="w-full"
                onClick={async () => {
                  try {
                    const res = await apiRequest<{ authorization_url: string }>("/auth/google/login");
                    window.location.href = res.authorization_url;
                  } catch (err) {
                    setError(err instanceof ApiError ? err.message : "Google sign-in is not configured");
                  }
                }}
              >
                Continue with Google
              </Button>
            </div>
          )}

          <p className="text-center text-xs text-[#777777] pt-2">
            New to PING?{" "}
            <Link href="/register" className="font-semibold text-[#171717] hover:underline">
              Create an account
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
