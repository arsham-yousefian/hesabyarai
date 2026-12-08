"use client";
import * as React from "react";
import { AlertCircle, CheckCircle2, Info, TriangleAlert, X } from "lucide-react";

type ToastTone = "success" | "error" | "warning" | "info";
type ToastInput = { title?: string; message: string; tone?: ToastTone; duration?: number };
type ToastItem = ToastInput & { id: number };
type ToastContextValue = { toast: (input: ToastInput) => void; dismiss: (id: number) => void };
const ToastContext = React.createContext<ToastContextValue | null>(null);
let nextId = 0;

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = React.useState<ToastItem[]>([]);
  const timers = React.useRef<Map<number, ReturnType<typeof setTimeout>>>(new Map());
  const dismiss = React.useCallback((id: number) => {
    setItems(current => current.filter(item => item.id !== id));
    const timer = timers.current.get(id); if (timer) clearTimeout(timer); timers.current.delete(id);
  }, []);
  const toast = React.useCallback((input: ToastInput) => {
    const id = ++nextId; setItems(current => [...current, { ...input, id }]);
    const timer = setTimeout(() => dismiss(id), input.duration ?? 4200); timers.current.set(id, timer);
  }, [dismiss]);
  React.useEffect(() => () => { timers.current.forEach(clearTimeout); timers.current.clear(); }, []);
  const icons = { success: CheckCircle2, error: AlertCircle, warning: TriangleAlert, info: Info };
  const tones = { success: "border-success-200", error: "border-danger-200", warning: "border-warning-200", info: "border-info-200" };
  return <ToastContext.Provider value={{ toast, dismiss }}>
    {children}
    <div aria-live="polite" aria-relevant="additions removals" className="fixed bottom-4 left-4 z-[120] flex w-[min(380px,calc(100vw-2rem))] flex-col gap-2">
      {items.map(item => { const Icon = icons[item.tone ?? "info"]; return <div key={item.id} className={`flex items-start gap-3 rounded-xl border bg-white p-3.5 shadow-modal ${tones[item.tone ?? "info"]}`}>
        <Icon className="mt-0.5 size-5 shrink-0 text-brand-700"/><div className="min-w-0 flex-1">{item.title && <p className="text-sm font-bold text-ink">{item.title}</p>}<p className="text-sm leading-6 text-muted-strong">{item.message}</p></div>
        <button aria-label="بستن اعلان" onClick={() => dismiss(item.id)} className="rounded-lg p-1 text-muted hover:bg-surface-muted"><X className="size-4"/></button>
      </div>; })}
    </div>
  </ToastContext.Provider>;
}
export function useToast() {
  const context = React.useContext(ToastContext);
  if (!context) throw new Error("useToast must be used within ToastProvider");
  return context;
}
