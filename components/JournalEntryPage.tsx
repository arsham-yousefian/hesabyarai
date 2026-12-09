"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowRight, Plus, Trash2, Save, Send, Sparkles, CalendarDays,
  Paperclip, ChevronDown, CheckCircle2, AlertTriangle, Info,
  FileText, Calculator, RotateCcw, X, Search, WandSparkles
} from "lucide-react";
import { Header, Sidebar } from "@/components/WorkspacePage";

type EntryLine = {
  id: number;
  account: string;
  description: string;
  debit: string;
  credit: string;
};

const accounts = [
  { code: "101", name: "صندوق" },
  { code: "102", name: "بانک ملت" },
  { code: "103", name: "بانک تجارت" },
  { code: "110", name: "حساب‌های دریافتنی" },
  { code: "120", name: "موجودی کالا" },
  { code: "201", name: "حساب‌های پرداختنی" },
  { code: "202", name: "مالیات پرداختنی" },
  { code: "301", name: "سرمایه" },
  { code: "401", name: "درآمد فروش خدمات" },
  { code: "501", name: "هزینه حقوق و دستمزد" },
  { code: "502", name: "هزینه اجاره" },
  { code: "503", name: "هزینه‌های اداری" },
  { code: "504", name: "هزینه کارمزد بانکی" }
];

const faDigits = (v: string) => v.replace(/[۰-۹]/g, d => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).replace(/[٠-٩]/g, d => String("٠١٢٣٤٥٦٧٨٩".indexOf(d)));
const amountValue = (v: string) => Number(faDigits(v).replace(/[,\s٬]/g, "")) || 0;
const formatAmount = (n: number) => new Intl.NumberFormat("fa-IR").format(n);

function Field({label,children, hint}:{label:string;children:React.ReactNode;hint?:string}) {
  return <label className="grid gap-1.5"><span className="text-[10px] font-semibold text-[#66756c]">{label}</span>{children}{hint&&<span className="text-[9px] text-[#9aa69f]">{hint}</span>}</label>;
}

export default function JournalEntryPage() {
  const [mobileOpen,setMobileOpen]=useState(false);
  const [date,setDate]=useState("۱۴۰۵/۱۱/۱۸");
  const [docType,setDocType]=useState("سند عمومی");
  const [reference,setReference]=useState("");
  const [description,setDescription]=useState("");
  const [lines,setLines]=useState<EntryLine[]>([
    {id:1,account:"502",description:"هزینه اجاره دفتر بهمن‌ماه",debit:"۲۸۰۰۰۰۰۰",credit:""},
    {id:2,account:"201",description:"بدهی به موجر",debit:"",credit:"۲۸۰۰۰۰۰۰"}
  ]);
  const [showAccounts,setShowAccounts]=useState<number|null>(null);
  const [accountSearch,setAccountSearch]=useState("");
  const [toast,setToast]=useState("");
  const [attachments,setAttachments]=useState<string[]>([]);
  const [showAi,setShowAi]=useState(false);

  const debit=useMemo(()=>lines.reduce((s,l)=>s+amountValue(l.debit),0),[lines]);
  const credit=useMemo(()=>lines.reduce((s,l)=>s+amountValue(l.credit),0),[lines]);
  const difference=debit-credit;
  const balanced=lines.length>=2 && debit>0 && debit===credit;
  const complete=balanced && lines.every(l=>l.account && (amountValue(l.debit)>0 || amountValue(l.credit)>0) && !(amountValue(l.debit)>0 && amountValue(l.credit)>0)) && description.trim().length>0;

  const updateLine=(id:number,key:keyof EntryLine,value:string)=>{
    setLines(old=>old.map(l=>l.id===id?{...l,[key]:value}:l));
  };
  const addLine=()=>setLines(old=>[...old,{id:Math.max(0,...old.map(l=>l.id))+1,account:"",description:"",debit:"",credit:""}]);
  const removeLine=(id:number)=>setLines(old=>old.length>2?old.filter(l=>l.id!==id):old);
  const notify=(message:string)=>{setToast(message);setTimeout(()=>setToast(""),3200);};
  const saveDraft=()=>notify("پیش‌نویس سند به‌صورت نمایشی ذخیره شد؛ ذخیره دائمی پس از اتصال Backend فعال می‌شود.");
  const submit=()=>{if(!complete){notify("برای ارسال، شرح سند و ردیف‌های معتبر و متوازن را کامل کنید.");return;}notify("سند برای تأیید آماده شد؛ ثبت نهایی در نسخه متصل به Backend انجام می‌شود.");};
  const applySuggestion=()=>{
    setDescription("ثبت هزینه اجاره دفتر در بهمن‌ماه ۱۴۰۵");
    setLines([
      {id:1,account:"502",description:"هزینه اجاره دفتر بهمن‌ماه",debit:"۲۸۰۰۰۰۰۰",credit:""},
      {id:2,account:"201",description:"بدهی به موجر",debit:"",credit:"۲۸۰۰۰۰۰۰"}
    ]);
    setShowAi(false);
    notify("پیشنهاد نمونه دستیار اعمال شد؛ قبل از ثبت، اطلاعات را بررسی کنید.");
  };

  return <div className="min-h-screen bg-[#F5F7FA]">
    <Sidebar mobileOpen={mobileOpen} close={()=>setMobileOpen(false)}/>
    <main className="min-h-screen lg:mr-[248px]">
      <Header onMenu={()=>setMobileOpen(true)}/>
      <div className="mx-auto max-w-[1500px] px-4 pb-10 pt-5 sm:px-6 xl:px-8">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="mb-1 flex items-center gap-2 text-[10px] text-[#9aa69f]"><Link href="/accounting" className="hover:text-[#107E60]">اسناد حسابداری</Link><span>/</span><span className="text-[#597165]">ثبت سند جدید</span></div>
            <div className="flex items-center gap-2"><h1 className="text-[19px] font-extrabold text-[#101C35]">ثبت سند حسابداری</h1><span className="rounded-md bg-[#eef3fb] px-2 py-1 text-[9px] font-medium text-[#7186b2]">پیش‌نویس جدید</span></div>
            <p className="mt-1 text-[10px] text-[#89958e]">اطلاعات سند را وارد کنید؛ توازن بدهکار و بستانکار به‌صورت لحظه‌ای کنترل می‌شود.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link href="/accounting" className="flex h-9 items-center gap-1.5 rounded-lg border border-[#e3eae5] bg-white px-3 text-[10px] text-[#66756c]"><ArrowRight size={14}/> بازگشت به اسناد</Link>
            <button onClick={saveDraft} className="flex h-9 items-center gap-1.5 rounded-lg border border-[#dce7df] bg-white px-3 text-[10px] font-semibold text-[#315e47]"><Save size={14}/> ذخیره پیش‌نویس</button>
            <button onClick={submit} disabled={!complete} className="flex h-9 items-center gap-1.5 rounded-lg bg-[#16B887] px-3.5 text-[10px] font-bold text-white disabled:cursor-not-allowed disabled:opacity-40"><Send size={13}/> ارسال برای تأیید</button>
          </div>
        </div>

        <div className="mb-4 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-[#E3E8F0] bg-white p-3.5"><div className="flex items-center gap-2 text-[#87948c]"><Calculator size={15}/><span className="text-[10px]">جمع بدهکار</span></div><p className="mt-2 text-[17px] font-extrabold text-[#315e47]"><span className="numeric">{formatAmount(debit)}</span><small className="mr-1 text-[9px] font-normal text-[#9aa69f]">تومان</small></p></div>
          <div className="rounded-xl border border-[#E3E8F0] bg-white p-3.5"><div className="flex items-center gap-2 text-[#87948c]"><Calculator size={15}/><span className="text-[10px]">جمع بستانکار</span></div><p className="mt-2 text-[17px] font-extrabold text-[#6176a5]"><span className="numeric">{formatAmount(credit)}</span><small className="mr-1 text-[9px] font-normal text-[#9aa69f]">تومان</small></p></div>
          <div className={`rounded-xl border p-3.5 ${balanced?"border-[#dcebe0] bg-[#f5faf6]":"border-[#f0e4d5] bg-[#fffaf3]"}`}><div className="flex items-center gap-2 text-[#87948c]">{balanced?<CheckCircle2 size={15} className="text-[#43815a]"/>:<AlertTriangle size={15} className="text-[#bd8749"/>}<span className="text-[10px]">اختلاف تراز</span></div><p className={`mt-2 text-[17px] font-extrabold ${balanced?"text-[#43815a]":"text-[#b68140]"}`}><span className="numeric">{formatAmount(Math.abs(difference))}</span><small className="mr-1 text-[9px] font-normal text-[#9aa69f]">تومان</small></p></div>
        </div>

        <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_290px]">
          <div className="space-y-4">
            <section className="rounded-2xl border border-[#E3E8F0] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)] sm:p-5">
              <div className="mb-4 flex items-center justify-between"><div><h2 className="text-[12px] font-bold text-[#263957]">اطلاعات اصلی سند</h2><p className="mt-0.5 text-[9px] text-[#98a39d]">مشخصات عمومی و تاریخ ثبت</p></div><FileText size={18} className="text-[#71927d]"/></div>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Field label="نوع سند"><div className="relative"><select value={docType} onChange={e=>setDocType(e.target.value)} className="h-10 w-full appearance-none rounded-lg border border-[#E3E8F0] bg-white px-3 pl-8 text-[10px] outline-none focus:border-[#9dbba8]"><option>سند عمومی</option><option>سند افتتاحیه</option><option>سند اصلاحی</option><option>سند اختتامیه</option><option>سند دریافت</option><option>سند پرداخت</option></select><ChevronDown size={13} className="pointer-events-none absolute left-3 top-3.5 text-[#94a198]"/></div></Field>
                <Field label="تاریخ سند"><div className="relative"><input value={date} onChange={e=>setDate(e.target.value)} dir="ltr" className="h-10 w-full rounded-lg border border-[#E3E8F0] px-3 pl-9 text-left text-[11px] outline-none focus:border-[#9dbba8]"/><CalendarDays size={14} className="absolute left-3 top-3 text-[#94a198]"/></div></Field>
                <Field label="شماره مرجع" hint="اختیاری"><input value={reference} onChange={e=>setReference(e.target.value)} placeholder="مثلاً INV-1405-0248" dir="ltr" className="h-10 w-full rounded-lg border border-[#E3E8F0] px-3 text-left text-[10px] outline-none focus:border-[#9dbba8]"/></Field>
                <Field label="واحد پول"><div className="flex h-10 items-center rounded-lg border border-[#E3E8F0] bg-[#fafcfb] px-3 text-[10px] text-[#66756c]">تومان <span className="mr-auto text-[9px] text-[#a0aaa4]">نمایش</span></div></Field>
              </div>
              <div className="mt-4"><Field label="شرح کلی سند"><textarea value={description} onChange={e=>setDescription(e.target.value)} rows={2} placeholder="شرح مختصر و روشن درباره علت ثبت این سند..." className="w-full resize-y rounded-lg border border-[#E3E8F0] px-3 py-2 text-[10px] leading-6 outline-none focus:border-[#9dbba8]"/></Field></div>
            </section>

            <section className="overflow-visible rounded-2xl border border-[#E3E8F0] bg-white shadow-[0_3px_14px_rgba(20,52,42,0.025)]">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#edf1ee] px-4 py-4 sm:px-5">
                <div><h2 className="text-[12px] font-bold text-[#263957]">آرتیکل‌های حسابداری</h2><p className="mt-0.5 text-[9px] text-[#98a39d]">برای هر ردیف، یک حساب و مبلغ بدهکار یا بستانکار انتخاب کنید.</p></div>
                <button onClick={addLine} className="flex h-8 items-center gap-1.5 rounded-lg border border-[#dce7df] px-3 text-[9px] font-bold text-[#315e47] hover:bg-[#f5faf6]"><Plus size={13}/> افزودن ردیف</button>
              </div>
              <div className="scrollbar-thin overflow-x-auto">
                <table className="w-full min-w-[850px] text-right">
                  <thead><tr className="bg-[#fafcfb] text-[9px] text-[#96a29b]"><th className="w-10 px-3 py-3 text-center">#</th><th className="px-3 py-3">کد و عنوان حساب</th><th className="px-3 py-3">شرح ردیف</th><th className="w-[150px] px-3 py-3">بدهکار (تومان)</th><th className="w-[150px] px-3 py-3">بستانکار (تومان)</th><th className="w-12 px-3 py-3">حذف</th></tr></thead>
                  <tbody>{lines.map((line,index)=><tr key={line.id} className="border-t border-[#f0f3f1] align-top">
                    <td className="px-3 py-3 text-center text-[10px] text-[#9aa69f]">{formatAmount(index+1)}</td>
                    <td className="relative min-w-[210px] px-3 py-2.5">
                      <button onClick={()=>{setShowAccounts(showAccounts===line.id?null:line.id);setAccountSearch("");}} className={`flex h-9 w-full items-center justify-between gap-2 rounded-lg border px-2.5 text-right text-[10px] ${line.account?"border-[#e5ece7] text-[#425349]":"border-dashed border-[#d9e4dc] text-[#9aa69f]"}`}><span>{line.account?`${line.account} · ${accounts.find(a=>a.code===line.account)?.name||"حساب انتخاب‌شده"}`:"انتخاب حساب از کدینگ..."}</span><ChevronDown size={13}/></button>
                      {showAccounts===line.id&&<div className="absolute right-3 top-[48px] z-20 w-[260px] rounded-xl border border-[#e4ebe6] bg-white p-2 shadow-xl"><div className="relative mb-2"><Search size={13} className="absolute right-2.5 top-2.5 text-[#9aa69f]"/><input value={accountSearch} onChange={e=>setAccountSearch(e.target.value)} autoFocus placeholder="جست‌وجوی کد یا نام حساب" className="h-8 w-full rounded-lg border border-[#e7ede9] pr-8 pl-2 text-[9px] outline-none"/></div><div className="max-h-48 overflow-y-auto">{accounts.filter(a=>(a.code+" "+a.name).includes(accountSearch)).map(a=><button key={a.code} onClick={()=>{updateLine(line.id,"account",a.code);setShowAccounts(null);}} className="flex w-full items-center justify-between rounded-md px-2 py-2 text-right text-[10px] hover:bg-[#f2f7f3]"><span>{a.name}</span><span className="numeric text-[9px] text-[#9aa69f]">{a.code}</span></button>)}</div></div>}
                    </td>
                    <td className="px-3 py-2.5"><input value={line.description} onChange={e=>updateLine(line.id,"description",e.target.value)} placeholder="شرح این ردیف..." className="h-9 w-full rounded-lg border border-[#E3E8F0] px-2.5 text-[10px] outline-none focus:border-[#9dbba8]"/></td>
                    <td className="px-3 py-2.5"><input value={line.debit} onChange={e=>updateLine(line.id,"debit",e.target.value)} inputMode="numeric" dir="ltr" placeholder="۰" className="h-9 w-full rounded-lg border border-[#E3E8F0] px-2.5 text-left text-[10px] tabular-nums outline-none focus:border-[#9dbba8]"/></td>
                    <td className="px-3 py-2.5"><input value={line.credit} onChange={e=>updateLine(line.id,"credit",e.target.value)} inputMode="numeric" dir="ltr" placeholder="۰" className="h-9 w-full rounded-lg border border-[#E3E8F0] px-2.5 text-left text-[10px] tabular-nums outline-none focus:border-[#9dbba8]"/></td>
                    <td className="px-3 py-2.5 text-center"><button onClick={()=>removeLine(line.id)} disabled={lines.length<=2} title="حذف ردیف" className="rounded-md p-2 text-[#bd887b] hover:bg-[#fff3f0] disabled:opacity-25"><Trash2 size={14}/></button></td>
                  </tr>)}</tbody>
                </table>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#edf1ee] bg-[#fbfcfb] px-4 py-3 sm:px-5"><span className="text-[9px] text-[#8d9992]">{formatAmount(lines.length)} ردیف ثبت‌شده</span><div className="flex gap-5 text-[10px]"><span className="text-[#557c62]">بدهکار: <b className="numeric">{formatAmount(debit)}</b></span><span className="text-[#657ba7]">بستانکار: <b className="numeric">{formatAmount(credit)}</b></span></div></div>
              <div className={`mx-4 my-3 flex items-center gap-2 rounded-lg px-3 py-2.5 text-[9px] sm:mx-5 ${balanced?"bg-[#eff7f1] text-[#107E60]":"bg-[#fff8ed] text-[#a9793e]"}`}>{balanced?<CheckCircle2 size={14}/>:<AlertTriangle size={14}/>}<span>{balanced?"سند از نظر تساوی جمع بدهکار و بستانکار متوازن است.":"سند هنوز متوازن نیست؛ اختلاف باید پیش از ارسال صفر شود."}</span><span className="mr-auto font-bold numeric">{formatAmount(Math.abs(difference))}</span></div>
            </section>

            <section className="rounded-2xl border border-[#E3E8F0] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)] sm:p-5">
              <div className="mb-3 flex items-center justify-between"><div><h2 className="text-[12px] font-bold text-[#263957]">پیوست‌ها و مستندات</h2><p className="mt-0.5 text-[9px] text-[#98a39d]">فاکتور، رسید یا فایل پشتیبان سند</p></div><Paperclip size={17} className="text-[#82958a]"/></div>
              <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-[#d8e4dc] bg-[#fbfdfb] px-4 py-5 text-center hover:bg-[#f5faf6]"><Paperclip size={19} className="mb-2 text-[#6f927c]"/><span className="text-[10px] font-semibold text-[#597165]">انتخاب فایل برای پیوست</span><span className="mt-1 text-[9px] text-[#9aa69f]">PDF، تصویر یا فایل سند · نسخه نمایشی</span><input type="file" multiple className="hidden" onChange={e=>setAttachments(Array.from(e.target.files||[]).map(f=>f.name))}/></label>
              {attachments.length>0&&<div className="mt-2 flex flex-wrap gap-2">{attachments.map(a=><span key={a} className="rounded-md bg-[#f1f5f2] px-2 py-1 text-[9px] text-[#64756a]">{a}</span>)}</div>}
            </section>
          </div>

          <aside className="space-y-3 xl:sticky xl:top-[84px]">
            <section className="rounded-2xl border border-[#E3E8F0] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)]">
              <div className="mb-3 flex items-center gap-2"><div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#EDF9F5] text-[#107E60]"><WandSparkles size={16}/></div><div><h3 className="text-[11px] font-bold text-[#263957]">کمک‌یار ثبت سند</h3><p className="text-[9px] text-[#9aa69f]">پیشنهاد مبتنی بر الگو · نمایشی</p></div></div>
              <p className="text-[9px] leading-6 text-[#7d8b82]">با توجه به شرح تراکنش، حساب‌های پیشنهادی و ساختار ثبت را بررسی کنید. پیشنهاد هوشمند جایگزین کنترل حسابدار نیست.</p>
              <button onClick={()=>setShowAi(!showAi)} className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg border border-[#dce8df] py-2 text-[9px] font-bold text-[#107E60] hover:bg-[#f5faf6]"><Sparkles size={13}/> پیشنهاد ثبت نمونه</button>
              {showAi&&<div className="mt-3 rounded-lg bg-[#f4f8f5] p-3"><p className="text-[9px] font-bold text-[#476b54]">الگوی پیشنهادی: هزینه اجاره</p><p className="mt-1 text-[9px] leading-5 text-[#7f8e83]">بدهکار: هزینه اجاره / بستانکار: حساب‌های پرداختنی</p><button onClick={applySuggestion} className="mt-2 text-[9px] font-bold text-[#107E60]">اعمال روی فرم</button></div>}
            </section>
            <section className="rounded-2xl border border-[#E3E8F0] bg-white p-4"><h3 className="mb-3 text-[11px] font-bold text-[#263957]">کنترل‌های پیش از ثبت</h3><div className="space-y-3">{[{label:"حداقل دو ردیف حسابداری",ok:lines.length>=2},{label:"تساوی بدهکار و بستانکار",ok:balanced},{label:"شرح کلی سند",ok:description.trim().length>0},{label:"تکمیل حساب و مبلغ هر ردیف",ok:lines.every(l=>l.account&&(amountValue(l.debit)>0||amountValue(l.credit)>0)&&!(amountValue(l.debit)>0&&amountValue(l.credit)>0))}].map(x=><div key={x.label} className="flex items-center gap-2 text-[9px]"><CheckCircle2 size={14} className={x.ok?"text-[#4d9364]":"text-[#c2c9c4]"}/><span className={x.ok?"text-[#526b59]":"text-[#9aa69f]"}>{x.label}</span></div>)}</div></section>
            <section className="rounded-xl border border-[#f0e6d8] bg-[#fffaf3] p-3"><div className="flex items-center gap-2 text-[#a9793e]"><Info size={14}/><b className="text-[9px]">نکته مهم</b></div><p className="mt-1 text-[9px] leading-5 text-[#9a825f]">ثبت نهایی اسناد باید در موتور حسابداری سمت سرور انجام شود. این فرم در حال حاضر صرفاً رابط آزمایشی است.</p></section>
          </aside>
        </div>
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e5ece7] bg-white px-4 py-3"><div className="flex items-center gap-2 text-[9px] text-[#87948c]"><Info size={14}/> {complete?"اطلاعات فرم کامل و متوازن است.":"برای ارسال، موارد ناقص را از بخش کنترل‌ها تکمیل کنید."}</div><div className="flex gap-2"><button onClick={()=>{setLines([{id:1,account:"",description:"",debit:"",credit:""},{id:2,account:"",description:"",debit:"",credit:""}]);setDescription("");setReference("");notify("فرم پاک‌سازی شد.");}} className="flex h-9 items-center gap-1.5 rounded-lg border border-[#e3eae5] px-3 text-[9px] text-[#77857c]"><RotateCcw size={13}/> پاک‌سازی فرم</button><button onClick={submit} disabled={!complete} className="flex h-9 items-center gap-1.5 rounded-lg bg-[#16B887] px-4 text-[9px] font-bold text-white disabled:opacity-40"><Send size={13}/> ارسال برای تأیید</button></div></div>
      </div>
    </main>
    {toast&&<div className="fixed bottom-5 left-5 z-[90] max-w-[min(420px,calc(100vw-40px))] rounded-xl bg-[#203e30] px-4 py-3 text-[10px] leading-6 text-white shadow-xl">{toast}</div>}
  </div>;
}
