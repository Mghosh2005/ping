import * as React from "react";
import { cn } from "@/lib/utils";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        "w-full h-10 px-3.5 rounded-xl border border-[#E8E7E1] bg-white text-sm text-[#171717] placeholder:text-[#9A9A94] focus:outline-none focus:ring-2 focus:ring-[#F6D94C] focus:border-[#171717]/30 transition",
        className
      )}
      {...props}
    />
  )
);
Input.displayName = "Input";

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn(
        "w-full p-3.5 rounded-xl border border-[#E8E7E1] bg-white text-sm text-[#171717] placeholder:text-[#9A9A94] focus:outline-none focus:ring-2 focus:ring-[#F6D94C] focus:border-[#171717]/30 transition",
        className
      )}
      {...props}
    />
  )
);
Textarea.displayName = "Textarea";
