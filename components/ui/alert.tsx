import * as React from "react";
import { AlertCircle, CheckCircle2, Info, TriangleAlert } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { BadgeTone } from "./badge";
const config: Record<Exclude<BadgeTone, "neutral">, { icon: LucideIcon; style: string }> = {
  success: { icon: CheckCircle2, style: "border-success-200 bg-success-50 text-success-800" },
  warning: { icon: TriangleAlert, style: "border-warning-200 bg-warning-50 text-warning-800" },
  danger: { icon: AlertCircle, style: "border-danger-200 bg-danger-50 text-danger-800" },
  info: { icon: Info, style: "border-info-200 bg-info-50 text-info-800" },
};
export function Alert({ tone = "info", title, children, className = "" }: { tone?: Exclude<BadgeTone, "neutral">; title?: string; children: React.ReactNode; className?: string }) {
  const item = config[tone]; const Icon = item.icon;
  return <div role="status" className={`flex gap-3 rounded-xl border p-3.5 text-sm ${item.style} ${className}`}><Icon className="mt-0.5 size-4 shrink-0"/><div className="min-w-0">{title && <p className="mb-1 font-bold">{title}</p>}<div className="leading-6">{children}</div></div></div>;
}
