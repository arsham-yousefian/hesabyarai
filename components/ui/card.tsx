import * as React from "react";

export function Card({ className = "", children, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <section className={`rounded-2xl border border-border bg-white shadow-card ${className}`} {...props}>{children}</section>;
}
export function CardHeader({ className = "", children, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={`flex flex-wrap items-start justify-between gap-3 border-b border-border-subtle px-5 py-4 ${className}`} {...props}>{children}</div>;
}
export function CardTitle({ className = "", children, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return <h2 className={`text-sm font-bold text-ink ${className}`} {...props}>{children}</h2>;
}
export function CardDescription({ className = "", children, ...props }: React.HTMLAttributes<HTMLParagraphElement>) {
  return <p className={`mt-1 text-xs leading-6 text-muted ${className}`} {...props}>{children}</p>;
}
export function CardContent({ className = "", children, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={`p-5 ${className}`} {...props}>{children}</div>;
}
