"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import {
  Activity, ArrowDownLeft, ArrowLeft, ArrowUpLeft, Bell, Building2,
  CalendarDays, Check, ChevronDown, ChevronLeft, CircleHelp, CreditCard,
  Download, FileCheck2, FilePlus2, FileText, LayoutDashboard, Menu,
  MoreHorizontal, Plus, Search, Settings2, ShieldCheck, Sparkles,
  TrendingDown, TrendingUp, Wallet, X, ArrowLeftRight, ReceiptText,
  Users, Landmark, Bot
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import {
  Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis
} from "recharts";

type Tx = {
  id: string;
  title: string;
  subtitle: string;
  date: string;
  amount: string;
  type: "income" | "expense";
  status: "تکمیل‌شده" | "در انتظار";
  initials: string;
};

const chartData = [
  { month: "فروردین", income: 82, expense: 46 },
  { month: "اردیبهشت", income: 96, expense: 58 },
  { month: "خرداد", income: 78, expense: 49 },
  { month: "تیر", income: 112, expense: 66 },
  { month: "مرداد", income: 104, expense: 61 },
  { month: "شهریور", income: 136, expense: 72 },
  { month: "مهر", income: 119, expense: 68 },
  { month: "آبان", income: 151, expense: 83 },
  { month: "آذر", income: 142, expense: 77 },
  { month: "دی", income: 169, expense: 91 },
  { month: "بهمن", income: 155, expense: 86 },
  { month: "اسفند", income: 188, expense: 102 }
];

const transactions: Tx[] = [
  { id: "INV-1405-0248", title: "دریافت از شرکت داده‌پردازان", subtitle: "فاکتور فروش · شرکت داده‌پردازان", date: "امروز، ۱۰:۴۲", amount: "۸۵,۰۰۰,۰۰۰", type: "income", status: "تکمیل‌شده", initials: "د" },
  { id: "EXP-1405-0182", title: "پرداخت اجاره دفتر", subtitle: "هزینه اداری · موجر", date: "امروز، ۰۹:۱۸", amount: "۲۸,۰۰۰,۰۰۰", type: "expense", status: "تکمیل‌شده", initials: "ا" },
  { id: "INV-1405-0247", title: "فروش خدمات پشتیبانی", subtitle: "فاکتور فروش · رایان سیستم", date: "دیروز، ۱۶:۳۰", amount: "۴۲,۵۰۰,۰۰۰", type: "income", status: "در انتظار", initials: "ر" },
  { id: "EXP-1405-0181", title: "خرید تجهیزات اداری", subtitle: "خرید · فروشگاه آریا", date: "دیروز، ۱۳:۰۵", amount: "۱۲,۸۰۰,۰۰۰", type: "expense", status: "تکمیل‌شده", initials: "خ" },
  { id: "INV-1405-0246", title: "دریافت پیش‌پرداخت پروژه", subtitle: "دریافت · گروه فناوری نوین", date: "۲ روز پیش", amount: "۶۰,۰۰۰,۰۰۰", type: "income", status: "تکمیل‌شده", initials: "ف" }
];

type NavItem = { label: string; href: string; icon: LucideIcon; active?: boolean; badge?: string; special?: boolean };
type NavGroup = { label: string; items: NavItem[] };

const navGroups: NavGroup[] = [
  {
    label: "نمای کلی",
    items: [{ label: "داشبورد", href: "/dashboard", icon: LayoutDashboard, active: true }]
  },
  {
    label: "عملیات مالی",
    items: [
      { label: "اسناد حسابداری", href: "/accounting", icon: FileText },
      { label: "فروش و فاکتورها", href: "/sales", icon: ReceiptText, badge: "۸" },
      { label: "خرید و تأمین‌کنندگان", href: "/purchases", icon: FilePlus2 },
      { label: "هزینه‌ها", href: "/expenses", icon: ArrowDownLeft },
      { label: "درآمدها", href: "/income", icon: ArrowUpLeft },
      { label: "بانک و صندوق", href: "/banking", icon: Landmark }
    ]
  },
  {
    label: "مدیریت و تحلیل",
    items: [
      { label: "گزارش‌های مالی", href: "/reports", icon: Activity },
      { label: "مشتریان و اشخاص", href: "/people", icon: Users },
      { label: "دستیار هوشمند", href: "/assistant", icon: Bot, special: true }
    ]
  }
];

function formatNumber(value: string) {
  return value;
}

function MetricCard({
  title, value, unit, change, positive, icon: Icon, tone
}: {
  title: string; value: string; unit: string; change: string;
  positive: boolean; icon: typeof Wallet; tone: string;
}) {
  return (
    <section className="rounded-2xl border border-[#e8eeea] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)]">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-[11px] font-medium text-[#78857f]">{title}</p>
          <div className="mt-2 flex items-baseline gap-1.5">
            <span className="text-[23px] font-bold tracking-tight text-[#1a2922] sm:text-[25px]">{value}</span>
            <span className="text-[10px] text-[#8a9690]">{unit}</span>
          </div>
        </div>
        <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${tone}`}>
          <Icon size={17} strokeWidth={1.8} />
        </div>
      </div>
      <div className="mt-3 flex items-center gap-1.5">
        <span className={`inline-flex items-center gap-0.5 rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${positive ? "bg-[#edf7f0] text-[#258153]" : "bg-[#fff2ed] text-[#d66b4b]"}`}>
          {positive ? <TrendingUp size={11} /> : <TrendingDown size={11} />}
          {change}
        </span>
        <span className="text-[10px] text-[#9aa59f]">نسبت به ماه قبل</span>
      </div>
    </section>
  );
}

export default function DashboardPage() {
  const [mobileMenu, setMobileMenu] = useState(false);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("همه");
  const [period, setPeriod] = useState("۱۲ ماه اخیر");
  const [showNotice, setShowNotice] = useState(true);

  const filteredTransactions = useMemo(() => transactions.filter((tx) => {
    const matchesQuery = `${tx.title} ${tx.subtitle} ${tx.id}`.toLowerCase().includes(query.toLowerCase());
    const matchesFilter = filter === "همه" || (filter === "دریافتی‌ها" && tx.type === "income") || (filter === "پرداختی‌ها" && tx.type === "expense");
    return matchesQuery && matchesFilter;
  }), [query, filter]);

  return (
    <div className="min-h-screen bg-[#f5f7f6]">
      {mobileMenu && <button aria-label="بستن منو" onClick={() => setMobileMenu(false)} className="fixed inset-0 z-40 bg-[#10251d]/35 lg:hidden" />}
      <aside className={`fixed inset-y-0 right-0 z-50 flex w-[248px] flex-col border-l border-[#e7ede9] bg-white transition-transform duration-200 lg:translate-x-0 ${mobileMenu ? "translate-x-0" : "translate-x-full lg:translate-x-0"}`}>
        <div className="flex h-[72px] items-center justify-between border-b border-[#edf1ee] px-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#1d5943] text-white shadow-sm">
              <Activity size={19} strokeWidth={2.2} />
            </div>
            <div>
              <p className="text-[16px] font-extrabold leading-5 text-[#173f35]">حساب‌یار <span className="text-[#398364]">AI</span></p>
              <p className="mt-0.5 text-[9px] font-medium tracking-[1.4px] text-[#9aa69f]">SMART FINANCE</p>
            </div>
          </div>
          <button onClick={() => setMobileMenu(false)} className="rounded-lg p-1.5 text-[#84918a] hover:bg-[#f4f7f5] lg:hidden"><X size={18} /></button>
        </div>

        <div className="mx-3 mt-4 rounded-xl border border-[#e9efeb] bg-[#fbfcfb] p-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#e8f1eb] text-[#285e47]"><Building2 size={17} /></div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[11px] font-bold text-[#2c3b33]">شرکت توسعه فناوری نوین</p>
              <p className="mt-0.5 text-[10px] text-[#929d97]">حساب سازمانی</p>
            </div>
            <ChevronDown size={15} className="text-[#9aa69f]" />
          </div>
        </div>

        <nav className="scrollbar-thin flex-1 overflow-y-auto px-3 pb-4 pt-4">
          {navGroups.map((group) => (
            <div key={group.label} className="mb-5">
              <p className="mb-2 px-3 text-[9px] font-bold tracking-wide text-[#a2ada7]">{group.label}</p>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link key={item.label} href={item.href} className={`group flex w-full items-center gap-3 rounded-lg px-3 py-[9px] text-right transition ${("active" in item && item.active) ? "bg-[#edf5f0] font-bold text-[#1d5943]" : "text-[#68766f] hover:bg-[#f6f8f7] hover:text-[#254b39]"}`}>
                      <Icon size={17} strokeWidth={1.8} />
                      <span className="flex-1 text-[11px]">{item.label}</span>
                      {"badge" in item && item.badge && <span className="rounded-md bg-[#f0f3f1] px-1.5 py-0.5 text-[9px] text-[#77847d]">{item.badge}</span>}
                      {"active" in item && item.active && <span className="h-1.5 w-1.5 rounded-full bg-[#2f765c]" />}
                      {"special" in item && item.special && <Sparkles size={13} className="text-[#6b9b7e" />}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-[#edf1ee] p-3">
          <div className="mb-2 rounded-xl bg-[#f5f8f6] p-3">
            <div className="mb-1.5 flex items-center gap-2 text-[#315d47]"><ShieldCheck size={15} /><span className="text-[10px] font-bold">امنیت اطلاعات شما</span></div>
            <p className="text-[9px] leading-5 text-[#87938c]">دسترسی‌ها و اطلاعات مالی شرکت تحت کنترل شماست.</p>
          </div>
          <button className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-[#718078] hover:bg-[#f6f8f7]"><Settings2 size={16} /><span className="text-[11px]">تنظیمات</span></button>
          <button className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-[#718078] hover:bg-[#f6f8f7]"><CircleHelp size={16} /><span className="text-[11px]">راهنما و پشتیبانی</span></button>
        </div>
      </aside>

      <main className="min-h-screen lg:mr-[248px]">
        <header className="sticky top-0 z-30 flex h-[68px] items-center justify-between border-b border-[#e9eeeb] bg-white/95 px-4 backdrop-blur-md sm:px-6 xl:px-8">
          <div className="flex items-center gap-3">
            <button onClick={() => setMobileMenu(true)} className="rounded-lg border border-[#e8eeea] p-2 text-[#52645a] lg:hidden"><Menu size={18} /></button>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-[14px] font-bold text-[#24352c] sm:text-[15px]">داشبورد</h1>
                <span className="hidden h-1 w-1 rounded-full bg-[#c4cec8] sm:block" />
                <span className="hidden text-[10px] text-[#98a39d] sm:block">نمای کلی عملکرد مالی</span>
              </div>
              <p className="mt-0.5 text-[10px] text-[#9aa59f]">دوشنبه، ۱۶ آذر ۱۴۰۵</p>
            </div>
          </div>
          <div className="flex items-center gap-2 sm:gap-3">
            <button className="hidden h-9 items-center gap-2 rounded-lg border border-[#e8eeea] px-3 text-[10px] text-[#65736b] hover:bg-[#f8faf9] sm:flex"><CalendarDays size={14} /> بازه زمانی <ChevronDown size={13} /></button>
            <button aria-label="اعلان‌ها" className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-[#e8eeea] text-[#65736b] hover:bg-[#f8faf9]"><Bell size={17} /><span className="absolute right-[7px] top-[7px] h-1.5 w-1.5 rounded-full border border-white bg-[#e17a58]" /></button>
            <div className="hidden h-8 w-px bg-[#edf1ee] sm:block" />
            <button className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#e7f0ea] text-[11px] font-bold text-[#285e47]">م</div>
              <div className="hidden text-right sm:block"><p className="text-[10px] font-bold text-[#405047]">مدیر سیستم</p><p className="text-[9px] text-[#9aa59f]">مدیر کل</p></div>
              <ChevronDown size={13} className="hidden text-[#9aa59f] sm:block" />
            </button>
          </div>
        </header>

        <div className="mx-auto max-w-[1500px] px-4 pb-8 pt-5 sm:px-6 xl:px-8">
          <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
            <div>
              <p className="text-[18px] font-extrabold tracking-tight text-[#24372d]">خلاصه وضعیت مالی <span className="text-[#3b8060]">.</span></p>
              <p className="mt-1 text-[11px] text-[#89958e]">در یک نگاه، وضعیت مالی کسب‌وکارتان را بررسی کنید.</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button onClick={() => alert("خروجی گزارش در نسخه بعدی فعال می‌شود.")} className="flex h-9 items-center gap-2 rounded-lg border border-[#e3eae5] bg-white px-3 text-[10px] font-semibold text-[#617168] shadow-sm hover:bg-[#f8faf9]"><Download size={14} /> خروجی گزارش</button>
              <button onClick={() => alert("فرم ثبت سند در مرحله بعد پیاده‌سازی می‌شود.")} className="flex h-9 items-center gap-2 rounded-lg bg-[#1d5943] px-3.5 text-[10px] font-bold text-white shadow-sm shadow-[#1d5943]/15 transition hover:bg-[#174a37]"><Plus size={15} /> ثبت عملیات جدید</button>
            </div>
          </div>

          {showNotice && (
            <div className="mb-4 flex items-center gap-3 rounded-xl border border-[#e7eee8] bg-[#f0f6f1] px-3.5 py-2.5">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white text-[#397655]"><Sparkles size={15} /></div>
              <p className="flex-1 text-[10px] leading-6 text-[#567060]"><strong className="font-bold text-[#315b43]">به حساب‌یار خوش آمدید.</strong> داده‌های این داشبورد آزمایشی هستند و برای نمایش قابلیت‌های محصول استفاده شده‌اند.</p>
              <button aria-label="بستن پیام" onClick={() => setShowNotice(false)} className="rounded-md p-1 text-[#8a9b90] hover:bg-white"><X size={14} /></button>
            </div>
          )}

          <div className="dashboard-grid">
            <MetricCard title="درآمد کل" value="۱,۲۸۴" unit="میلیون تومان" change="۱۲.۸٪" positive icon={ArrowDownLeft} tone="bg-[#edf6ef] text-[#2d8054]" />
            <MetricCard title="هزینه کل" value="۵۲۶" unit="میلیون تومان" change="۴.۳٪" positive={false} icon={ArrowUpLeft} tone="bg-[#fff2ed] text-[#d47757]" />
            <MetricCard title="سود خالص" value="۷۵۸" unit="میلیون تومان" change="۱۸.۶٪" positive icon={Wallet} tone="bg-[#eef2fb] text-[#6176b2]" />
            <MetricCard title="مانده نقدینگی" value="۳۴۲" unit="میلیون تومان" change="۶.۲٪" positive icon={CreditCard} tone="bg-[#f5f0fb] text-[#8b6caf]" />
          </div>

          <div className="content-grid mt-4">
            <section className="min-w-0 rounded-2xl border border-[#e8eeea] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)] sm:p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-[12px] font-bold text-[#2c3d33]">روند درآمد و هزینه</h2>
                  <p className="mt-0.5 text-[10px] text-[#98a39d]">مقایسه جریان مالی در طول زمان</p>
                </div>
                <select value={period} onChange={(e) => setPeriod(e.target.value)} className="h-8 rounded-lg border border-[#e9efeb] bg-white px-2 text-[10px] text-[#68766e] outline-none focus:border-[#9bb9a5]">
                  <option>۱۲ ماه اخیر</option><option>۶ ماه اخیر</option><option>۳ ماه اخیر</option>
                </select>
              </div>
              <div className="mb-3 flex items-center gap-4">
                <span className="flex items-center gap-1.5 text-[10px] text-[#748178]"><i className="h-2 w-2 rounded-full bg-[#397b5a]" /> درآمد</span>
                <span className="flex items-center gap-1.5 text-[10px] text-[#748178]"><i className="h-2 w-2 rounded-full bg-[#e6a17d]" /> هزینه</span>
                <span className="mr-auto text-[9px] text-[#a1aaa5]">میلیون تومان</span>
              </div>
              <div className="h-[235px] w-full" dir="ltr">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={period === "۳ ماه اخیر" ? chartData.slice(-3) : period === "۶ ماه اخیر" ? chartData.slice(-6) : chartData} margin={{ top: 8, right: 4, left: -18, bottom: 0 }}>
                    <defs>
                      <linearGradient id="incomeFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#397b5a" stopOpacity={0.17} /><stop offset="95%" stopColor="#397b5a" stopOpacity={0} /></linearGradient>
                      <linearGradient id="expenseFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#e6a17d" stopOpacity={0.15} /><stop offset="95%" stopColor="#e6a17d" stopOpacity={0} /></linearGradient>
                    </defs>
                    <CartesianGrid stroke="#eef2ef" strokeDasharray="3 4" vertical={false} />
                    <XAxis dataKey="month" tick={{ fill: "#98a39d", fontSize: 9, fontFamily: "Vazirmatn, Tahoma" }} axisLine={false} tickLine={false} interval="preserveStartEnd" />
                    <YAxis tick={{ fill: "#a3ada7", fontSize: 9 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ direction: "rtl", textAlign: "right", border: "1px solid #e8eeea", borderRadius: 10, fontFamily: "Vazirmatn, Tahoma", fontSize: 11 }} formatter={(value) => [`${value} میلیون`, ""]} />
                    <Area type="monotone" dataKey="income" name="درآمد" stroke="#397b5a" strokeWidth={2.2} fill="url(#incomeFill)" />
                    <Area type="monotone" dataKey="expense" name="هزینه" stroke="#e6a17d" strokeWidth={2} fill="url(#expenseFill)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </section>

            <section className="rounded-2xl border border-[#e8eeea] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)] sm:p-5">
              <div className="mb-4 flex items-center justify-between">
                <div><h2 className="text-[12px] font-bold text-[#2c3d33]">وضعیت اسناد</h2><p className="mt-0.5 text-[10px] text-[#98a39d]">وضعیت گردش اسناد مالی</p></div>
                <button aria-label="گزینه‌های وضعیت اسناد" className="rounded-lg p-1.5 text-[#9aa69f] hover:bg-[#f6f8f7]"><MoreHorizontal size={17} /></button>
              </div>
              <div className="flex items-center gap-4 py-2">
                <div className="relative flex h-[116px] w-[116px] shrink-0 items-center justify-center rounded-full" style={{ background: "conic-gradient(#397b5a 0 66%, #e8b17f 66% 84%, #e8ece9 84% 100%)" }}>
                  <div className="flex h-[84px] w-[84px] flex-col items-center justify-center rounded-full bg-white"><span className="text-[23px] font-extrabold text-[#263a2e]">۲۴۸</span><span className="text-[9px] text-[#98a39d]">کل اسناد</span></div>
                </div>
                <div className="min-w-0 flex-1 space-y-3">
                  {[["ثبت‌شده","۱۶۴","#397b5a"],["در انتظار تأیید","۴۵","#e8b17f"],["پیش‌نویس","۳۹","#dfe6e1"]].map(([label, count, color]) => (
                    <div key={label} className="flex items-center justify-between gap-2"><span className="flex items-center gap-1.5 text-[10px] text-[#758179]"><i className="h-2 w-2 rounded-full" style={{ background: color }} />{label}</span><b className="text-[11px] text-[#405047]">{count}</b></div>
                  ))}
                </div>
              </div>
              <div className="mt-4 rounded-xl bg-[#f7f9f8] p-3">
                <div className="mb-1 flex items-center justify-between"><span className="text-[10px] font-semibold text-[#52645a]">نیازمند اقدام شما</span><span className="rounded-md bg-[#fff0e5] px-1.5 py-0.5 text-[9px] font-bold text-[#c47a43]">۱۲ مورد</span></div>
                <p className="text-[9px] leading-5 text-[#8b9790]">اسناد منتظر بررسی و تأیید نهایی هستند.</p>
                <button onClick={() => alert("صفحه بررسی اسناد در مرحله بعد پیاده‌سازی می‌شود.")} className="mt-2 flex items-center gap-1 text-[10px] font-bold text-[#397b5a]">مشاهده اسناد <ChevronLeft size={13} /></button>
              </div>
            </section>
          </div>

          <section className="mt-4 overflow-hidden rounded-2xl border border-[#e8eeea] bg-white shadow-[0_3px_14px_rgba(20,52,42,0.025)]">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#edf1ee] px-4 py-4 sm:px-5">
              <div><h2 className="text-[12px] font-bold text-[#2c3d33]">آخرین تراکنش‌ها</h2><p className="mt-0.5 text-[10px] text-[#98a39d]">مرور آخرین رویدادهای مالی ثبت‌شده</p></div>
              <button onClick={() => alert("صفحه همه تراکنش‌ها در مرحله بعد پیاده‌سازی می‌شود.")} className="flex items-center gap-1 text-[10px] font-bold text-[#397b5a]">مشاهده همه <ChevronLeft size={13} /></button>
            </div>
            <div className="flex flex-wrap items-center gap-2 px-4 py-3 sm:px-5">
              <div className="relative min-w-[180px] flex-1 sm:max-w-[270px]">
                <Search size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-[#a2ada6]" />
                <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="جست‌وجوی تراکنش..." className="h-8 w-full rounded-lg border border-[#e9efeb] bg-[#fbfcfb] pr-9 pl-3 text-[10px] text-[#4c5d53] outline-none placeholder:text-[#a7b0aa] focus:border-[#a7c3b0]" />
              </div>
              <div className="flex items-center gap-1 rounded-lg bg-[#f5f7f6] p-1">
                {["همه", "دریافتی‌ها", "پرداختی‌ها"].map((item) => <button key={item} onClick={() => setFilter(item)} className={`rounded-md px-2.5 py-1 text-[9px] transition ${filter === item ? "bg-white font-bold text-[#315e47] shadow-sm" : "text-[#849088] hover:text-[#40574a]"}`}>{item}</button>)}
              </div>
            </div>
            <div className="scrollbar-thin overflow-x-auto">
              <table className="w-full min-w-[680px] border-collapse text-right">
                <thead><tr className="bg-[#fafcfb] text-[9px] font-semibold text-[#99a49e]"><th className="px-5 py-2.5 font-semibold">شرح تراکنش</th><th className="px-4 py-2.5 font-semibold">شناسه</th><th className="px-4 py-2.5 font-semibold">تاریخ</th><th className="px-4 py-2.5 font-semibold">مبلغ (تومان)</th><th className="px-4 py-2.5 font-semibold">وضعیت</th><th className="px-4 py-2.5 font-semibold">جزئیات</th></tr></thead>
                <tbody>
                  {filteredTransactions.map((tx) => (
                    <tr key={tx.id} className="border-t border-[#f0f3f1] transition hover:bg-[#fcfdfc]">
                      <td className="px-5 py-3"><div className="flex items-center gap-2.5"><div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-[11px] font-bold ${tx.type === "income" ? "bg-[#edf6ef] text-[#367d53]" : "bg-[#fff2ed] text-[#ca795a]"}`}>{tx.initials}</div><div><p className="text-[10px] font-bold text-[#45544b]">{tx.title}</p><p className="mt-0.5 text-[9px] text-[#a0aaa4]">{tx.subtitle}</p></div></div></td>
                      <td className="px-4 py-3"><span className="ltr text-[9px] text-[#8a9790]">{tx.id}</span></td>
                      <td className="px-4 py-3 text-[9px] text-[#829087]">{tx.date}</td>
                      <td className={`px-4 py-3 text-[10px] font-bold ${tx.type === "income" ? "text-[#367d53]" : "text-[#c9795a]"}`}><span className="numeric">{tx.type === "income" ? "+" : "−"} {formatNumber(tx.amount)}</span></td>
                      <td className="px-4 py-3"><span className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[9px] font-medium ${tx.status === "تکمیل‌شده" ? "bg-[#eff7f1] text-[#4d8b63]" : "bg-[#fff6e9] text-[#ba8747]"}`}>{tx.status === "تکمیل‌شده" ? <Check size={10} /> : <span className="h-1.5 w-1.5 rounded-full bg-[#d49a4d]" />}{tx.status}</span></td>
                      <td className="px-4 py-3"><button aria-label="نمایش جزئیات تراکنش" onClick={() => alert(`شناسه تراکنش: ${tx.id}`)} className="rounded-md p-1.5 text-[#9ba69f] hover:bg-[#f1f5f2]"><ArrowLeft size={14} /></button></td>
                    </tr>
                  ))}
                  {filteredTransactions.length === 0 && <tr><td colSpan={6} className="py-8 text-center text-[11px] text-[#98a39d]">تراکنشی با این مشخصات پیدا نشد.</td></tr>}
                </tbody>
              </table>
            </div>
            <div className="flex items-center justify-between border-t border-[#edf1ee] px-5 py-3 text-[9px] text-[#9aa59f]"><span>نمایش {filteredTransactions.length} تراکنش از {transactions.length} مورد</span><span>اطلاعات نمایشی</span></div>
          </section>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 px-1 text-[9px] text-[#a1aca5]">
            <span>© ۱۴۰۵ حساب‌یار AI · تمامی حقوق محفوظ است.</span>
            <span className="flex items-center gap-1.5"><span className="h-1.5 w-1.5 rounded-full bg-[#65a77c]" /> محیط آزمایشی · نسخه ۰.۱.۰</span>
          </div>
        </div>
      </main>
    </div>
  );
}
