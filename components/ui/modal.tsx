"use client";
import * as React from "react";
import { X } from "lucide-react";
import { Button } from "./button";

export function Modal({ open, onClose, title, description, children, footer, size = "md" }: {
  open: boolean; onClose: () => void; title: string; description?: string; children: React.ReactNode; footer?: React.ReactNode; size?: "sm" | "md" | "lg";
}) {
  React.useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", onKey); document.body.style.overflow = previous; };
  }, [open, onClose]);
  if (!open) return null;
  const width = size === "sm" ? "max-w-md" : size === "lg" ? "max-w-3xl" : "max-w-xl";
  return <div className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/40 p-3 backdrop-blur-[2px]" onMouseDown={e => { if (e.target === e.currentTarget) onClose(); }}>
    <section role="dialog" aria-modal="true" aria-labelledby="modal-title" className={`max-h-[90vh] w-full ${width} overflow-y-auto rounded-2xl border border-border bg-white shadow-modal`}>
      <header className="flex items-start justify-between gap-4 border-b border-border-subtle px-5 py-4"><div><h2 id="modal-title" className="text-base font-bold text-ink">{title}</h2>{description && <p className="mt-1 text-xs leading-6 text-muted">{description}</p>}</div><Button variant="ghost" size="icon" onClick={onClose} aria-label="بستن پنجره"><X className="size-4"/></Button></header>
      <div className="p-5">{children}</div>
      {footer && <footer className="flex flex-wrap justify-end gap-2 border-t border-border-subtle px-5 py-4">{footer}</footer>}
    </section>
  </div>;
}
