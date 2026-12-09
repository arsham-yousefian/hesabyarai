"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  BarChart3,
  BookOpen,
  CalendarDays,
  Download,
  FileSpreadsheet,
  RefreshCw,
  Scale,
  Wallet,
} from "lucide-react";

type ReportKey =
  | "dashboard"
  | "trial-balance"
  | "general-ledger"
  | "profit-loss"
  | "balance-sheet"
  | "cash-flow"
  | "party-ledger";
type Payload = {
  report: string;
  basis: string;
  currency_unit: string;
  rows: Record<string, any>[];
  totals: Record<string, any>;
};
const reports: { key: ReportKey; title: string; description: string }[] = [
  {
    key: "dashboard",
    title: "داشبورد مالی",
    description: "نمای کلی عملکرد و وضعیت مالی شرکت",
  },
  {
    key: "trial-balance",
    title: "تراز آزمایشی",
    description: "گردش بدهکار و بستانکار و مانده حساب‌ها",
  },
  {
    key: "general-ledger",
    title: "دفتر کل",
    description: "ردیف اسناد قطعی به تفکیک حساب",
  },
  {
    key: "profit-loss",
    title: "سود و زیان",
    description: "درآمد، هزینه و نتیجه عملکرد دوره",
  },
  {
    key: "balance-sheet",
    title: "ترازنامه",
    description: "دارایی، بدهی و حقوق مالکانه تا تاریخ گزارش",
  },
  {
    key: "cash-flow",
    title: "جریان نقدی",
    description: "ورودی و خروجی حساب‌های صندوق و بانک",
  },
  {
    key: "party-ledger",
    title: "دفتر اشخاص",
    description: "گردش حساب‌های دارای طرف حساب تفصیلی",
  },
];
const labels: Record<string, string> = {
  account_id: "شناسه حساب",
  code: "کد",
  account_code: "کد حساب",
  name: "حساب",
  account_name: "حساب",
  account_type: "نوع",
  debit: "بدهکار",
  credit: "بستانکار",
  net_debit: "مانده بدهکار",
  net_credit: "مانده بستانکار",
  date: "تاریخ",
  entry_number: "شماره سند",
  description: "شرح",
  contact_name: "طرف حساب",
  balance: "مانده",
  revenue: "درآمد",
  expense: "هزینه",
  net_profit: "سود خالص",
  assets: "دارایی",
  liabilities: "بدهی",
  equity: "حقوق مالکانه",
  cash_in: "ورودی نقد",
  cash_out: "خروجی نقد",
  net_change: "تغییر خالص",
  cash_and_bank: "نقد و بانک",
  receivables: "مطالبات",
  payables: "بدهی به تأمین‌کنندگان",
  posted_entries: "اسناد قطعی",
  trial_debit: "جمع بدهکار",
  trial_credit: "جمع بستانکار",
};
const money = (v: any) =>
  typeof v === "number" ? new Intl.NumberFormat("fa-IR").format(v) : v;
export default function ReportsCenter() {
  const [company, setCompany] = useState("");
  const [accountOptions, setAccountOptions] = useState<any[]>([]);
  const [contactOptions, setContactOptions] = useState<any[]>([]);
  const [report, setReport] = useState<ReportKey>("dashboard");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [account, setAccount] = useState("");
  const [contact, setContact] = useState("");
  const [data, setData] = useState<Payload | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      let companyId = company;
      if (!companyId) {
        const me = await fetch("/api/v1/auth/me", { credentials: "include" });
        if (!me.ok)
          throw new Error("برای مشاهده گزارش‌ها ابتدا وارد حساب شوید.");
        const profile = await me.json();
        companyId = profile.active_company_id || "";
        if (!companyId) throw new Error("ابتدا یک شرکت را انتخاب کنید.");
        setCompany(companyId);
      }
      if (!accountOptions.length || !contactOptions.length) {
        const [chartRes, peopleRes] = await Promise.all([
          fetch(`/api/v1/companies/${companyId}/finance/chart`, {
            credentials: "include",
          }),
          fetch(`/api/v1/companies/${companyId}/finance/people`, {
            credentials: "include",
          }),
        ]);
        if (chartRes.ok) {
          const chart = await chartRes.json();
          setAccountOptions(chart.accounts || []);
        }
        if (peopleRes.ok) setContactOptions(await peopleRes.json());
      }
      const q = new URLSearchParams();
      if (start) q.set("start_date", start);
      if (end) q.set("end_date", end);
      if (account && report === "general-ledger") q.set("account_id", account);
      if (contact && report === "party-ledger") q.set("contact_id", contact);
      const response = await fetch(
        `/api/v1/companies/${companyId}/reports/${report}?${q.toString()}`,
        { credentials: "include", cache: "no-store" },
      );
      const body = await response.json();
      if (!response.ok)
        throw new Error(body.detail || "دریافت گزارش ناموفق بود.");
      setData(body);
    } catch (e: any) {
      setError(e.message || "خطای نامشخص در دریافت گزارش.");
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [
    company,
    report,
    start,
    end,
    account,
    contact,
    accountOptions.length,
    contactOptions.length,
  ]);
  useEffect(() => {
    const key = new URLSearchParams(window.location.search).get("report") || "";
    const aliases: Record<string, ReportKey> = {
      income: "profit-loss",
      trial: "trial-balance",
      balance: "balance-sheet",
      cash: "cash-flow",
      parties: "party-ledger",
    };
    const selected = aliases[key] || key;
    if (reports.some((r) => r.key === selected))
      setReport(selected as ReportKey);
  }, []);
  useEffect(() => {
    load();
  }, [load]);
  const columns = useMemo(
    () =>
      data?.rows?.length
        ? Object.keys(data.rows[0]).filter(
            (k) => !k.endsWith("_id") && k !== "entry_id",
          )
        : [],
    [data],
  );
  const totals = Object.entries(data?.totals || {}).filter(
    ([k, v]) => typeof v === "number" && k !== "row_count",
  );
  const exportCsv = () => {
    if (!data) return;
    const cols = columns;
    const csv = [
      cols.map((c) => labels[c] || c).join(","),
      ...data.rows.map((r) =>
        cols
          .map(
            (c) =>
              `"${(typeof r[c] === "string" && /^[=+@\-\t\r]/.test(r[c]) ? "'" + r[c] : String(r[c] ?? "")).replaceAll('"', '""')}"`,
          )
          .join(","),
      ),
    ].join("\n");
    const blob = new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `hesabyar-${report}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <section className="space-y-4" dir="rtl">
      <div className="rounded-2xl border border-[#e6ece8] bg-white p-4">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-extrabold text-[#101C35]">
              مرکز گزارش‌گیری
            </h2>
            <p className="mt-1 text-[11px] text-[#829087]">
              منبع گزارش‌ها: اسناد قطعی شرکت انتخاب‌شده · واحد:{" "}
              {data?.currency_unit === "rial"
                ? "ریال"
                : data?.currency_unit || "واحد پایه شرکت"}
            </p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={load}
              className="flex h-9 items-center gap-2 rounded-lg border px-3 text-xs"
            >
              <RefreshCw size={14} /> به‌روزرسانی
            </button>
            <button
              onClick={exportCsv}
              disabled={!data || !data.rows.length}
              className="flex h-9 items-center gap-2 rounded-lg bg-[#16B887] px-3 text-xs text-white disabled:opacity-40"
            >
              <Download size={14} /> خروجی CSV
            </button>
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="grid gap-1 text-[11px] text-[#69776e]">
            گزارش
            <select
              value={report}
              onChange={(e) => setReport(e.target.value as ReportKey)}
              className="h-10 rounded-lg border border-[#e2e9e4] bg-white px-3 text-xs"
            >
              {reports.map((x) => (
                <option key={x.key} value={x.key}>
                  {x.title}
                </option>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-[11px] text-[#69776e]">
            از تاریخ
            <input
              type="date"
              value={start}
              onChange={(e) => setStart(e.target.value)}
              className="h-10 rounded-lg border border-[#e2e9e4] px-3 text-xs"
            />
          </label>
          <label className="grid gap-1 text-[11px] text-[#69776e]">
            تا تاریخ
            <input
              type="date"
              value={end}
              onChange={(e) => setEnd(e.target.value)}
              className="h-10 rounded-lg border border-[#e2e9e4] px-3 text-xs"
            />
          </label>
          {report === "general-ledger" && (
            <label className="grid gap-1 text-[11px] text-[#69776e]">
              حساب
              <select
                value={account}
                onChange={(e) => setAccount(e.target.value)}
                className="h-10 rounded-lg border border-[#e2e9e4] bg-white px-3 text-xs"
              >
                <option value="">همه حساب‌ها</option>
                {accountOptions.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.code} · {a.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          {report === "party-ledger" && (
            <label className="grid gap-1 text-[11px] text-[#69776e]">
              طرف حساب
              <select
                value={contact}
                onChange={(e) => setContact(e.target.value)}
                className="h-10 rounded-lg border border-[#e2e9e4] bg-white px-3 text-xs"
              >
                <option value="">همه اشخاص</option>
                {contactOptions.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      </div>
      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
          <AlertCircle size={16} />
          {error}
        </div>
      )}
      {loading && (
        <div className="rounded-xl border bg-white p-8 text-center text-xs text-[#718078]">
          در حال محاسبه گزارش از اسناد قطعی…
        </div>
      )}
      {!loading && data && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {totals.map(([key, value]) => (
              <div
                key={key}
                className="rounded-xl border border-[#e6ece8] bg-white p-4"
              >
                <p className="text-[11px] text-[#849188]">
                  {labels[key] || key}
                </p>
                <p className="mt-2 text-lg font-extrabold text-[#315e47]">
                  {money(value)}{" "}
                  <span className="text-[9px] font-normal text-[#9aa69f]">
                    {["posted_entries", "row_count"].includes(key)
                      ? "مورد"
                      : data.currency_unit === "rial"
                        ? "ریال"
                        : data.currency_unit}
                  </span>
                </p>
              </div>
            ))}
          </div>
          {data.totals.balanced === false && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
              تراز گزارش برابر نیست؛ کدینگ و اسناد قطعی را بررسی کنید.
            </div>
          )}
          <div className="overflow-hidden rounded-2xl border border-[#e6ece8] bg-white">
            <div className="flex items-center justify-between border-b p-4">
              <div>
                <h3 className="text-sm font-bold text-[#263957]">
                  {reports.find((x) => x.key === report)?.title}
                </h3>
                <p className="mt-1 text-[10px] text-[#8c9991]">
                  {data.rows.length.toLocaleString("fa-IR")} ردیف · فقط اسناد
                  قطعی
                </p>
              </div>
              <span className="rounded-md bg-[#EDF9F5] px-2 py-1 text-[10px] text-[#107E60]">
                Live data
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[700px] text-right text-xs">
                <thead className="bg-[#f7faf8] text-[#78877d]">
                  <tr>
                    {columns.map((c) => (
                      <th
                        key={c}
                        className="whitespace-nowrap px-3 py-3 font-semibold"
                      >
                        {labels[c] || c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.rows.map((row, i) => (
                    <tr
                      key={
                        row.line_id ||
                        `${row.entry_id || row.account_id || "row"}-${i}`
                      }
                      className="border-t border-[#edf1ee]"
                    >
                      {columns.map((c) => (
                        <td
                          key={c}
                          className="whitespace-nowrap px-3 py-3 text-[#435349]"
                        >
                          {typeof row[c] === "number" &&
                          [
                            "debit",
                            "credit",
                            "net_debit",
                            "net_credit",
                            "balance",
                          ].includes(c)
                            ? money(row[c])
                            : String(row[c] ?? "—")}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              {!data.rows.length && (
                <div className="p-10 text-center text-xs text-[#87948c]">
                  برای این بازه داده‌ای در اسناد قطعی وجود ندارد.
                </div>
              )}
            </div>
          </div>
          {data.totals.truncated && (
            <p className="text-[10px] text-amber-700">
              نمایش به ۲۰۰۰ ردیف محدود شده است. برای خروجی کامل باید صفحه‌بندی
              گزارش فعال شود.
            </p>
          )}
        </>
      )}
    </section>
  );
}
