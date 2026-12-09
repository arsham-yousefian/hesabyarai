"use client";
import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, ArrowUpLeft, BriefcaseBusiness, RefreshCw, Sparkles, TrendingUp, Wallet } from "lucide-react";

type AdvisorData = { recommendations: any[]; summary: any; limitations: string[] };
type ScenarioData = any;
const fmt = (n: any) => new Intl.NumberFormat("fa-IR").format(Number(n || 0));
async function api(path: string, init?: RequestInit) {
  const r = await fetch(path, { ...init, credentials: "include", cache: "no-store",
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) } });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || "خطا در دریافت اطلاعات");
  return data;
}
function Metric({ label, value, icon: Icon }: any) {
  return <div className="rounded-2xl border border-[#e3e8f0] bg-white p-4">
    <div className="flex items-center justify-between text-xs text-slate-500"><span>{label}</span><Icon size={17} className="text-emerald-600"/></div>
    <div className="mt-3 text-xl font-extrabold text-[#263957]">{fmt(value)}</div>
    <div className="mt-1 text-[10px] text-slate-400">واحد پول پایه شرکت</div>
  </div>;
}
export default function BusinessAdvisorWorkspace() {
  const [company, setCompany] = useState("");
  const [data, setData] = useState<AdvisorData | null>(null);
  const [liquidity, setLiquidity] = useState<any>(null);
  const [scenario, setScenario] = useState<ScenarioData>(null);
  const [revenue, setRevenue] = useState("10");
  const [expense, setExpense] = useState("5");
  const [collection, setCollection] = useState("85");
  const [payment, setPayment] = useState("95");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setBusy(true); setError("");
    try {
      const me = await api("/api/v1/auth/me");
      if (!me.active_company_id) throw new Error("ابتدا یک شرکت فعال انتخاب کنید.");
      setCompany(me.active_company_id);
      const [result, liquidityResult] = await Promise.all([
        api(`/api/v1/companies/${me.active_company_id}/intelligence/advisor`),
        api(`/api/v1/companies/${me.active_company_id}/intelligence/liquidity-report?months=6`)
      ]);
      setData(result);
      setLiquidity(liquidityResult);
    } catch (e: any) { setError(e.message || "خطا"); }
    finally { setBusy(false); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const runScenario = async () => {
    if (!company) return;
    setBusy(true); setError("");
    try {
      const result = await api(`/api/v1/companies/${company}/intelligence/scenario`, {
        method: "POST", body: JSON.stringify({ months: 6,
          revenue_growth_percent: Number(revenue), expense_growth_percent: Number(expense),
          collection_rate: Number(collection)/100, payment_rate: Number(payment)/100 })
      });
      setScenario(result);
    } catch (e: any) { setError(e.message || "خطا در سناریوسازی"); }
    finally { setBusy(false); }
  };
  return <div className="space-y-5">
    <section className="overflow-hidden rounded-2xl bg-[#142541] p-5 text-white sm:p-7">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div><div className="mb-3 flex items-center gap-2 text-emerald-300"><Sparkles size={18}/><span className="text-xs font-bold">PHASE 10.1 · BUSINESS INTELLIGENCE</span></div>
          <h1 className="text-xl font-extrabold sm:text-2xl">مشاور هوشمند مالی و کسب‌وکار</h1>
          <p className="mt-2 max-w-2xl text-xs leading-6 text-slate-300">تحلیل داده‌های قطعی شرکت، شناسایی ریسک‌ها و ارائه پیشنهادهای قابل بررسی برای تصمیم‌گیری بهتر.</p>
        </div>
        <button onClick={load} disabled={busy} className="flex items-center gap-2 rounded-xl border border-white/20 px-3 py-2 text-xs hover:bg-white/10"><RefreshCw size={14}/> بروزرسانی تحلیل</button>
      </div>
      <div className="mt-5 flex flex-wrap gap-2 text-[10px] text-slate-300"><span className="rounded-full bg-white/10 px-3 py-1.5">مبنای محاسبه: اسناد قطعی</span><span className="rounded-full bg-white/10 px-3 py-1.5">پیشنهادها نیازمند تأیید مدیر</span><span className="rounded-full bg-white/10 px-3 py-1.5">سناریوهای قابل تنظیم</span></div>
    </section>
    {error && <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">{error}</div>}
    {data && <>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Metric label="درآمد ثبت‌شده" value={data.summary.revenue} icon={TrendingUp}/>
        <Metric label="هزینه ثبت‌شده" value={data.summary.expense} icon={Activity}/>
        <Metric label="نتیجه عملیاتی" value={data.summary.operating_result} icon={Wallet}/>
        <Metric label="مطالبات باز" value={data.summary.receivables} icon={ArrowUpLeft}/>
      </div>
      {liquidity && <section className="rounded-2xl border border-[#e3e8f0] bg-white p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div><div className="flex items-center gap-2 text-emerald-700"><Wallet size={18}/><span className="text-xs font-bold">PHASE 10.3 · LIQUIDITY INTELLIGENCE</span></div>
            <h2 className="mt-2 font-bold text-[#263957]">گزارش جامع نقدینگی و داده‌های بانکی</h2>
            <p className="mt-1 text-[10px] text-slate-500">ترکیب مانده دفترکل قطعی، آخرین مانده صورت‌حساب‌های واردشده و وضعیت تطبیق</p></div>
          <span className="rounded-full bg-slate-100 px-3 py-1.5 text-[10px] text-slate-600">تا {liquidity.generated_on}</span>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Metric label="مانده صورت‌حساب‌های واردشده" value={liquidity.summary.statement_cash_total ?? liquidity.summary.statement_cash_partial_total ?? 0} icon={Wallet}/>
          <Metric label="مانده نقد دفترکل قطعی" value={liquidity.summary.posted_ledger_cash_total} icon={Activity}/>
          <Metric label="تراکنش‌های تطبیق‌نشده" value={liquidity.summary.unmatched_transactions} icon={AlertTriangle}/>
          <Metric label="حساب‌های دارای مغایرت مانده" value={liquidity.summary.accounts_with_balance_difference} icon={TrendingUp}/>
        </div>
        <div className="mt-4 overflow-x-auto"><table className="w-full min-w-[760px] text-right text-xs">
          <thead className="bg-slate-50 text-slate-500"><tr>{["بانک / حساب","آخرین مانده صورت‌حساب","مانده دفترکل","اختلاف","تطبیق‌نشده","وضعیت"].map(x=><th key={x} className="p-3">{x}</th>)}</tr></thead>
          <tbody className="divide-y divide-slate-100">{liquidity.accounts.map((a:any)=><tr key={a.bank_account_id}>
            <td className="p-3"><b>{a.display_name}</b><div className="mt-1 text-[10px] text-slate-500">{a.bank_name} · {a.masked_account}</div></td>
            <td className="p-3">{a.statement_balance == null ? "داده موجود نیست" : fmt(a.statement_balance)}<div className="mt-1 text-[10px] text-slate-400">{a.statement_as_of || "—"}</div></td>
            <td className="p-3">{a.ledger_balance == null ? "حساب نقد و معادل نقد نیست" : fmt(a.ledger_balance)}</td>
            <td className="p-3">{a.balance_difference == null ? "—" : fmt(a.balance_difference)}</td>
            <td className="p-3">{fmt(a.unmatched_transactions)}</td>
            <td className="p-3"><span className={`rounded-full px-2 py-1 ${a.reconciliation_status==="balanced"?"bg-emerald-50 text-emerald-700":a.reconciliation_status==="difference"?"bg-red-50 text-red-700":"bg-amber-50 text-amber-700"}`}>{a.reconciliation_status==="balanced"?"متوازن":a.reconciliation_status==="difference"?"دارای اختلاف":a.reconciliation_status==="stale_statement"?"صورت‌حساب قدیمی":a.reconciliation_status==="ledger_account_not_cash_equivalent"?"حساب دفترکل نامعتبر":"نیازمند صورت‌حساب"}</span></td>
          </tr>)}</tbody></table></div>
        <div className="mt-4"><h3 className="text-xs font-bold text-[#263957]">پیش‌بینی مانده نقدینگی بر اساس فاکتورهای باز</h3><div className="mt-2 overflow-x-auto"><table className="w-full min-w-[620px] text-right text-xs"><thead className="text-slate-500"><tr>{["ماه","مانده ابتدای ماه","وصول مورد انتظار","پرداخت مورد انتظار","مانده پایان ماه","ریسک"].map(x=><th key={x} className="p-2">{x}</th>)}</tr></thead><tbody>{liquidity.projected_liquidity.months.map((m:any)=><tr key={m.month} className="border-t border-slate-100"><td className="p-2">{m.month}</td><td className="p-2">{fmt(m.opening_cash)}</td><td className="p-2">{fmt(m.expected_collections)}</td><td className="p-2">{fmt(m.expected_payments)}</td><td className="p-2 font-bold">{fmt(m.projected_closing_cash)}</td><td className="p-2">{m.risk==="critical"?"بحرانی":m.risk==="warning"?"هشدار":"عادی"}</td></tr>)}</tbody></table></div></div>
        <div className="mt-4"><h3 className="text-xs font-bold text-[#263957]">روند گردش بانکی ماهانه</h3><div className="mt-2 overflow-x-auto"><table className="w-full min-w-[620px] text-right text-xs"><thead className="text-slate-500"><tr>{["ماه","واریز","برداشت","خالص گردش","تعداد تراکنش"].map(x=><th key={x} className="p-2">{x}</th>)}</tr></thead><tbody>{liquidity.monthly_bank_activity.map((m:any)=><tr key={m.month} className="border-t border-slate-100"><td className="p-2">{m.month}</td><td className="p-2">{fmt(m.bank_inflows)}</td><td className="p-2">{fmt(m.bank_outflows)}</td><td className="p-2">{fmt(m.net_bank_movement)}</td><td className="p-2">{fmt(m.transaction_count)}</td></tr>)}</tbody></table></div></div>
        <p className="mt-3 rounded-lg bg-amber-50 p-3 text-[10px] leading-5 text-amber-900">مانده صورت‌حساب از آخرین مانده واردشده در CSV استخراج می‌شود؛ اتصال زنده بانکی هنوز فعال نیست. گردش واردشده به‌تنهایی سند قطعی نیست و با مانده دفترکل جمع نمی‌شود.</p>
      </section>}
      <section className="rounded-2xl border border-[#e3e8f0] bg-white p-4 sm:p-5">
        <div className="mb-4 flex items-center justify-between"><div><h2 className="font-bold text-[#263957]">پیشنهادهای مدیریتی</h2><p className="mt-1 text-[10px] text-slate-500">بر اساس دفترکل قطعی، فاکتورهای باز و قواعد تحلیلی</p></div><span className="rounded-full bg-emerald-50 px-3 py-1 text-[10px] text-emerald-700">{fmt(data.summary.count)} پیشنهاد</span></div>
        <div className="grid gap-3">
          {data.recommendations.map((r: any) => <article key={r.id} className="rounded-xl border border-slate-200 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-bold text-[#263957]">{r.title}</h3><span className={`rounded-full px-2.5 py-1 text-[10px] ${r.priority === "high" ? "bg-red-50 text-red-700" : r.priority === "medium" ? "bg-amber-50 text-amber-700" : "bg-slate-100 text-slate-600"}`}>{r.priority === "high" ? "اولویت بالا" : r.priority === "medium" ? "اولویت متوسط" : "تکمیل داده"}</span></div>
            <p className="mt-3 text-xs leading-6 text-slate-700">{r.finding}</p><div className="mt-2 rounded-lg bg-emerald-50/70 p-3"><p className="text-[10px] font-bold text-emerald-800">اقدام پیشنهادی</p><p className="mt-1 text-xs leading-6 text-emerald-900">{r.recommended_action}</p></div>
            <p className="mt-2 text-[10px] text-slate-500">اثر مورد انتظار: {r.estimated_impact} · اطمینان: {r.confidence === "medium" ? "متوسط" : "پایین"}</p>
          </article>)}
        </div>
      </section>
    </>}
    <section className="rounded-2xl border border-[#e3e8f0] bg-white p-4 sm:p-5">
      <div className="mb-4 flex items-center gap-2"><BriefcaseBusiness size={19} className="text-emerald-600"/><div><h2 className="font-bold text-[#263957]">سناریوساز کسب‌وکار</h2><p className="mt-1 text-[10px] text-slate-500">اثر تغییر درآمد، هزینه و نرخ وصول/پرداخت را بررسی کن.</p></div></div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[["رشد درآمد (%)",revenue,setRevenue],["رشد هزینه (%)",expense,setExpense],["نرخ وصول مطالبات (%)",collection,setCollection],["نرخ پرداخت بدهی (%)",payment,setPayment]].map(([label,value,setter]: any) => <label key={label} className="text-xs text-slate-600">{label}<input type="number" value={value} onChange={e=>setter(e.target.value)} min={0} className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-emerald-500"/></label>)}
      </div>
      <button disabled={busy || !company} onClick={runScenario} className="mt-4 flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-50"><Sparkles size={15}/> محاسبه سناریو</button>
      {scenario && <div className="mt-5 space-y-3 rounded-xl bg-slate-50 p-4">
        <h3 className="text-sm font-bold text-[#263957]">نتیجه سناریوی شما</h3>
        <div className="grid gap-3 sm:grid-cols-3"><Metric label="نتیجه عملیاتی پایه" value={scenario.baseline.operating_result} icon={Wallet}/><Metric label="نتیجه عملیاتی سناریو" value={scenario.projected.operating_result} icon={TrendingUp}/><Metric label="تغییر نتیجه" value={scenario.projected.result_change} icon={Activity}/></div>
        <div className="overflow-x-auto"><table className="w-full min-w-[520px] text-right text-xs"><thead><tr className="border-b text-slate-500"><th className="p-2">ماه</th><th className="p-2">وصول پیش‌بینی‌شده</th><th className="p-2">پرداخت پیش‌بینی‌شده</th><th className="p-2">مانده نقدی</th></tr></thead><tbody>{scenario.cash_flow.months.map((m:any)=><tr key={m.month} className="border-b border-slate-200"><td className="p-2">{m.month}</td><td className="p-2">{fmt(m.expected_collections)}</td><td className="p-2">{fmt(m.expected_payments)}</td><td className="p-2">{fmt(m.projected_closing_cash)} {m.risk !== "normal" && <AlertTriangle size={13} className="inline text-amber-600"/>}</td></tr>)}</tbody></table></div>
      </div>}
    </section>
    <section className="rounded-xl border border-amber-200 bg-amber-50 p-4"><div className="flex items-center gap-2 text-amber-900"><AlertTriangle size={16}/><b className="text-xs">محدودیت و مسئولیت تصمیم</b></div><ul className="mt-2 list-disc space-y-1 pr-5 text-[10px] leading-5 text-amber-900">{(data?.limitations || ["سناریوها بر اساس فرض‌های کاربر و داده‌های ثبت‌شده محاسبه می‌شوند."]).map((x:string,i:number)=><li key={i}>{x}</li>)}<li>این پیشنهادها تصمیم خودکار نیستند و هیچ سند یا پرداختی را اجرا نمی‌کنند.</li></ul></section>
  </div>;
}
