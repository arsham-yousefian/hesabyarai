"use client";
import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity, ArrowDownLeft, ArrowLeftRight, ArrowUpLeft, Bell, Bot, BriefcaseBusiness, Building2,
  CalendarDays, ChevronDown, FilePlus2, FileText, Landmark, LayoutDashboard,
  Menu, ReceiptText, Settings2, ShieldCheck, Sparkles, Users, X
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

type NavItem = { label: string; href: string; icon: LucideIcon; special?: boolean };
type NavGroup = { title: string; items: NavItem[] };

const groups: NavGroup[] = [
  { title: "نمای کلی", items: [{ label: "داشبورد", href: "/dashboard", icon: LayoutDashboard }] },
  { title: "عملیات مالی", items: [
    { label: "اسناد حسابداری", href: "/accounting", icon: FileText },
    { label: "فروش و فاکتورها", href: "/sales", icon: ReceiptText },
    { label: "خرید و تأمین‌کنندگان", href: "/purchases", icon: FilePlus2 },
    { label: "هزینه‌ها", href: "/expenses", icon: ArrowDownLeft },
    { label: "درآمدها", href: "/income", icon: ArrowUpLeft },
    { label: "دریافت و پرداخت", href: "/receivables", icon: ArrowLeftRight },
    { label: "بانک و صندوق", href: "/banking", icon: Landmark },
  ]},
  { title: "مدیریت و تحلیل", items: [
    { label: "گزارش‌های مالی", href: "/reports", icon: Activity },
    { label: "مشتریان و اشخاص", href: "/people", icon: Users },
    { label: "مشاور مالی و کسب‌وکار", href: "/advisor", icon: BriefcaseBusiness, special: true },
    { label: "دستیار هوشمند", href: "/assistant", icon: Bot, special: true },
  ]},
  { title: "سیستم", items: [{ label: "تنظیمات", href: "/settings", icon: Settings2 }, { label: "اعضا و دسترسی‌ها", href: "/settings/team", icon: Users }, { label: "امنیت و نشست‌ها", href: "/settings/security", icon: ShieldCheck }] },
];

function Sidebar({ open, onClose, companyName }: { open: boolean; onClose: () => void; companyName: string }) {
  const pathname = usePathname();
  return <>
    {open && <button aria-label="بستن منو" onClick={onClose} className="fixed inset-0 z-40 bg-slate-950/35 lg:hidden"/>}
    <aside data-brand-nav="true" className={`fixed inset-y-0 right-0 z-50 flex w-[264px] flex-col border-l border-border bg-white transition-transform duration-200 lg:translate-x-0 ${open ? "translate-x-0" : "translate-x-full lg:translate-x-0"}`}>
      <div className="flex h-[72px] items-center justify-between border-b border-border-subtle px-5">
        <Link href="/dashboard" className="flex items-center gap-3" onClick={onClose}>
          <span className="grid size-10 place-items-center rounded-xl bg-brand-800 text-white"><Activity size={20}/></span>
          <span><span className="block text-base font-extrabold leading-5 text-brand-900">حساب‌یار <b className="text-brand-500">AI</b></span><span className="mt-0.5 block text-[9px] tracking-[1.4px] text-muted">SMART FINANCE</span></span>
        </Link>
        <button onClick={onClose} aria-label="بستن" className="rounded-lg p-2 text-muted hover:bg-surface-muted lg:hidden"><X size={18}/></button>
      </div>
      <Link href="/companies" className="mx-3 mt-4 flex items-center gap-3 rounded-xl border border-border bg-surface-muted p-3 text-right">
        <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-brand-100 text-brand-800"><Building2 size={17}/></span>
        <span className="min-w-0 flex-1"><span className="block truncate text-xs font-bold text-ink">{companyName || "انتخاب شرکت"}</span><span className="mt-0.5 block text-[10px] text-muted">فضای کاری سازمانی</span></span><ChevronDown size={15} className="text-muted"/>
      </Link>
      <nav className="scrollbar-thin flex-1 overflow-y-auto px-3 py-5">
        {groups.map(group => <section key={group.title} className="mb-5"><h2 className="mb-2 px-3 text-[10px] font-bold text-muted">{group.title}</h2><div className="grid gap-1">
          {group.items.map(item => { const Icon = item.icon; const active = pathname === item.href || (item.href !== "/dashboard" && pathname.startsWith(`${item.href}/`)); return <Link key={item.href} href={item.href} onClick={onClose} className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-xs transition-colors ${active ? "bg-brand-50 font-bold text-brand-800" : item.special ? "text-brand-700 hover:bg-brand-50/70" : "text-muted-strong hover:bg-surface-muted hover:text-ink"}`}>
            <Icon size={17} strokeWidth={1.8}/><span className="flex-1">{item.label}</span>{item.special && <Sparkles size={14} className="text-brand-500"/>}{active && <span className="size-1.5 rounded-full bg-brand-500"/>}
          </Link>; })}
        </div></section>)}
      </nav>
      <div className="border-t border-border-subtle p-3"><div className="rounded-xl bg-brand-50 p-3"><div className="mb-1.5 flex items-center gap-2 text-brand-800"><ShieldCheck size={15}/><span className="text-xs font-bold">امنیت اطلاعات</span></div><p className="text-[10px] leading-5 text-brand-700/80">دسترسی‌ها بر اساس نقش و شرکت کنترل می‌شوند.</p></div></div>
    </aside>
  </>;
}

function Header({ onMenu, title, userName }: { onMenu: () => void; title?: string; userName: string }) {
  return <header className="sticky top-0 z-30 flex h-[68px] items-center justify-between border-b border-border bg-white/95 px-4 backdrop-blur-md sm:px-6 xl:px-8">
    <div className="flex min-w-0 items-center gap-3"><button onClick={onMenu} aria-label="باز کردن منو" className="rounded-xl border border-border p-2 text-muted-strong lg:hidden"><Menu size={18}/></button><div className="min-w-0"><p className="truncate text-sm font-bold text-ink">{title || "فضای کاری حساب‌یار"}</p><p className="mt-0.5 hidden text-[10px] text-muted sm:block">مدیریت یکپارچه مالی و حسابداری</p></div></div>
    <div className="flex items-center gap-2 sm:gap-3"><button className="hidden h-9 items-center gap-2 rounded-xl border border-border px-3 text-xs text-muted-strong hover:bg-surface-muted sm:flex"><CalendarDays size={14}/> دوره مالی <ChevronDown size={13}/></button><button aria-label="اعلان‌ها" className="relative grid size-9 place-items-center rounded-xl border border-border text-muted-strong hover:bg-surface-muted"><Bell size={17}/><span className="absolute right-2 top-2 size-1.5 rounded-full bg-warning-500"/></button><span className="mx-1 hidden h-7 w-px bg-border sm:block"/><button className="flex items-center gap-2 rounded-xl p-1.5 hover:bg-surface-muted"><span className="grid size-8 place-items-center rounded-full bg-brand-100 text-xs font-bold text-brand-800">م</span><span className="hidden text-right sm:block"><span className="block text-xs font-bold text-ink">{userName || "کاربر"}</span><span className="block text-[10px] text-muted">حساب کاربری</span></span><ChevronDown size={13} className="hidden text-muted sm:block"/></button></div>
  </header>;
}

export function WorkspaceShell({ children, title }: { children: React.ReactNode; title?: string }) {
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const [companyName, setCompanyName] = React.useState("");
  const [userName, setUserName] = React.useState("");
  React.useEffect(() => {
    let alive = true;
    Promise.all([fetch("/api/v1/auth/me", { credentials: "include" }), fetch("/api/v1/auth/companies", { credentials: "include" })])
      .then(async ([meResponse, companiesResponse]) => {
        if (meResponse.status === 401) { window.location.href = "/login"; return; }
        if (!meResponse.ok || !companiesResponse.ok) return;
        const me = await meResponse.json(); const companies = await companiesResponse.json();
        if (!alive) return;
        setUserName(me.user.full_name);
        const active = companies.find((item: { company: { id: string; name: string } }) => item.company.id === me.active_company_id);
        setCompanyName(active?.company.name || "انتخاب شرکت");
      }).catch(() => undefined);
    return () => { alive = false; };
  }, []);
  return <div className="min-h-screen bg-page"><Sidebar open={mobileOpen} onClose={() => setMobileOpen(false)} companyName={companyName}/><main className="min-h-screen lg:mr-[264px]"><Header title={title} userName={userName} onMenu={() => setMobileOpen(true)}/><div className="mx-auto w-full max-w-[1600px] px-4 py-5 sm:px-6 xl:px-8">{children}</div></main></div>;
}
