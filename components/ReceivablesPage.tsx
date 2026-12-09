"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
 ArrowRight, ArrowDownToLine, ArrowUpFromLine, Wallet, Landmark, Users,
 Search, Plus, CalendarDays, ChevronDown, CheckCircle2, Clock3, FileText,
 ArrowUpRight, ArrowDownLeft, ReceiptText, BookOpen, Filter, Download,
 AlertCircle, X, Save, Send, CircleDollarSign
} from "lucide-react";
import { Header, Sidebar } from "@/components/WorkspacePage";

type Tx={id:string;kind:"receipt"|"payment";party:string;date:string;method:string;account:string;amount:number;ref:string;status:"ثبت‌شده"|"در انتظار";invoice?:string;note:string};
type Invoice={id:string;customer:string;date:string;due:string;total:number;paid:number};
const initialInvoices:Invoice[]=[
 {id:"INV-1405-0247",customer:"رایان سیستم",date:"۱۴۰۵/۱۱/۱۷",due:"۱۴۰۵/۱۲/۱۷",total:42500000,paid:12500000},
 {id:"INV-1405-0249",customer:"شرکت داده‌پردازان",date:"۱۴۰۵/۱۱/۱۸",due:"۱۴۰۵/۱۲/۱۸",total:75000000,paid:0},
 {id:"INV-1405-0245",customer:"گروه فناوری نوین",date:"۱۴۰۵/۱۱/۱۲",due:"۱۴۰۵/۱۱/۲۸",total:60000000,paid:30000000},
 {id:"INV-1405-0242",customer:"شرکت داده‌پردازان",date:"۱۴۰۵/۱۱/۰۸",due:"۱۴۰۵/۱۱/۲۰",total:32000000,paid:32000000}
];
const initialTx:Tx[]=[
 {id:"RCV-1405-0088",kind:"receipt",party:"رایان سیستم",date:"۱۴۰۵/۱۱/۱۸",method:"واریز بانکی",account:"بانک ملت",amount:12500000,ref:"TRX-882190",status:"ثبت‌شده",invoice:"INV-1405-0247",note:"بخشی از تسویه فاکتور پشتیبانی"},
 {id:"RCV-1405-0087",kind:"receipt",party:"گروه فناوری نوین",date:"۱۴۰۵/۱۱/۱۶",method:"چک",account:"اسناد دریافتنی",amount:30000000,ref:"CHK-00912",status:"ثبت‌شده",invoice:"INV-1405-0245",note:"دریافت چک بابت فاکتور توسعه"},
 {id:"PAY-1405-0041",kind:"payment",party:"شرکت رایانه‌گستر",date:"۱۴۰۵/۱۱/۱۶",method:"واریز بانکی",account:"بانک تجارت",amount:18000000,ref:"TRX-771022",status:"ثبت‌شده",note:"علی‌الحساب خرید تجهیزات"},
 {id:"RCV-1405-0086",kind:"receipt",party:"شرکت داده‌پردازان",date:"۱۴۰۵/۱۱/۱۵",method:"کارت‌خوان",account:"بانک ملت",amount:32000000,ref:"POS-44012",status:"ثبت‌شده",invoice:"INV-1405-0242",note:"تسویه فاکتور"}
];
const customers=["شرکت داده‌پردازان","رایان سیستم","گروه فناوری نوین"];
const suppliers=["شرکت رایانه‌گستر","فروشگاه آریا","تأمین کالای شرق"];
const fa=(n:number)=>new Intl.NumberFormat("fa-IR").format(Math.round(n));
const money=(n:number)=>`${fa(n)} تومان`;
const parse=(s:string)=>Number(s.replace(/[۰-۹]/g,d=>String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).replace(/[,\s٬]/g,""))||0;
export default function ReceivablesPage(){
 const [mobileOpen,setMobileOpen]=useState(false);
 const [tab,setTab]=useState<"overview"|"receipt"|"payment"|"ledger">("overview");
 const [transactions,setTransactions]=useState<Tx[]>(initialTx);
 const [invoices,setInvoices]=useState<Invoice[]>(initialInvoices);
 const [kind,setKind]=useState<"receipt"|"payment">("receipt");
 const [party,setParty]=useState(customers[0]);
 const [date,setDate]=useState("۱۴۰۵/۱۱/۱۹");
 const [method,setMethod]=useState("واریز بانکی");
 const [account,setAccount]=useState("بانک ملت");
 const [amount,setAmount]=useState("۱۲۵۰۰۰۰۰");
 const [ref,setRef]=useState("");
 const [invoiceId,setInvoiceId]=useState(initialInvoices[0].id);
 const [note,setNote]=useState("");
 const [search,setSearch]=useState("");
 const [ledgerCustomer,setLedgerCustomer]=useState(customers[0]);
 const [statusFilter,setStatusFilter]=useState("همه");
 const [toast,setToast]=useState("");
 const [showForm,setShowForm]=useState(false);

 const totalReceipts=transactions.filter(t=>t.kind==="receipt"&&t.status==="ثبت‌شده").reduce((s,t)=>s+t.amount,0);
 const totalPayments=transactions.filter(t=>t.kind==="payment"&&t.status==="ثبت‌شده").reduce((s,t)=>s+t.amount,0);
 const totalAR=invoices.reduce((s,i)=>s+Math.max(0,i.total-i.paid),0);
 const overdue=invoices.filter(i=>i.due==="۱۴۰۵/۱۱/۲۰"&&i.total>i.paid).reduce((s,i)=>s+i.total-i.paid,0);
 const openInvoices=invoices.filter(i=>i.total>i.paid);
 const visible=transactions.filter(t=>(tab==="receipt"?t.kind==="receipt":tab==="payment"?t.kind==="payment":true)&&`${t.id} ${t.party} ${t.ref}`.includes(search)&&(statusFilter==="همه"||t.status===statusFilter));
 const ledgerInvoices=invoices.filter(i=>i.customer===ledgerCustomer);
 const ledgerTx=transactions.filter(t=>t.party===ledgerCustomer&&t.kind==="receipt");
 const ledgerBalance=ledgerInvoices.reduce((s,i)=>s+i.total-i.paid,0);
 const selectedInvoice=invoices.find(i=>i.id===invoiceId);
 const remaining=selectedInvoice?selectedInvoice.total-selectedInvoice.paid:0;
 const notify=(m:string)=>{setToast(m);setTimeout(()=>setToast(""),3500);};
 const openNew=(k:"receipt"|"payment")=>{setKind(k);setTab(k);setParty(k==="receipt"?customers[0]:suppliers[0]);setAmount("");setRef("");setNote("");setShowForm(true);};
 const saveTransaction=()=>{
  const value=parse(amount);
  if(!party||value<=0){notify("طرف حساب و مبلغ معتبر را وارد کنید.");return;}
  if(kind==="receipt"&&selectedInvoice&&selectedInvoice.customer!==party){notify("مشتری انتخاب‌شده با مشتری فاکتور مطابقت ندارد.");return;}
  if(kind==="receipt"&&selectedInvoice&&value>remaining){notify("مبلغ تخصیص‌یافته از مانده فاکتور بیشتر است.");return;}
  const id=`${kind==="receipt"?"RCV":"PAY"}-1405-${String(transactions.filter(t=>t.kind===kind).length+89).padStart(4,"0")}`;
  const tx:Tx={id,kind,party,date,method,account,amount:value,ref,status:"ثبت‌شده",invoice:kind==="receipt"?invoiceId:undefined,note};
  setTransactions(old=>[tx,...old]);
  if(kind==="receipt"&&selectedInvoice){
   setInvoices(old=>old.map(i=>i.id===invoiceId?{...i,paid:i.paid+value}:i));
  }
  setShowForm(false);
  notify(kind==="receipt"?"دریافت در نسخه نمایشی ثبت و به فاکتور تخصیص داده شد.":"پرداخت در نسخه نمایشی ثبت شد.");
 };
 const changeTab=(t:typeof tab)=>{setTab(t);setShowForm(false);};
 return <div className="min-h-screen bg-[#F5F7FA]">
  <Sidebar mobileOpen={mobileOpen} close={()=>setMobileOpen(false)}/>
  <main className="min-h-screen lg:mr-[248px]"><Header onMenu={()=>setMobileOpen(true)}/>
   <div className="mx-auto max-w-[1500px] px-4 pb-10 pt-5 sm:px-6 xl:px-8">
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3"><div><div className="mb-1 flex items-center gap-2 text-[10px] text-[#9aa69f]"><span>عملیات مالی</span><span>/</span><span className="text-[#597165]">دریافت و پرداخت</span></div><h1 className="text-[19px] font-extrabold text-[#101C35]">دریافت، پرداخت و دفتر حساب</h1><p className="mt-1 text-[10px] text-[#89958e]">مدیریت گردش وجه، تخصیص دریافت به فاکتور و کنترل مانده اشخاص.</p></div><div className="flex flex-wrap gap-2"><button onClick={()=>openNew("receipt")} className="flex h-9 items-center gap-1.5 rounded-lg bg-[#16B887] px-3 text-[10px] font-bold text-white"><ArrowDownToLine size={14}/> ثبت دریافت</button><button onClick={()=>openNew("payment")} className="flex h-9 items-center gap-1.5 rounded-lg border border-[#dce7df] bg-white px-3 text-[10px] font-semibold text-[#315e47]"><ArrowUpFromLine size={14}/> ثبت پرداخت</button></div></div>

    <div className="mb-4 grid grid-cols-2 gap-3 xl:grid-cols-4">
     {[{label:"کل دریافت‌های ثبت‌شده",value:totalReceipts,icon:ArrowDownToLine,color:"text-[#107E60]"},{label:"کل پرداخت‌های ثبت‌شده",value:totalPayments,icon:ArrowUpFromLine,color:"text-[#7184a9]"},{label:"مانده حساب دریافتنی",value:totalAR,icon:Wallet,color:"text-[#b68140]"},{label:"فاکتورهای باز",value:openInvoices.length,icon:ReceiptText,color:"text-[#52675a]",unit:"فاکتور"}].map(x=><div key={x.label} className="rounded-xl border border-[#E3E8F0] bg-white p-3.5"><div className="flex items-center gap-2 text-[#87948c]"><x.icon size={14}/><span className="text-[10px]">{x.label}</span></div><p className={`mt-2 text-[16px] font-extrabold ${x.color}`}><span className="numeric">{fa(x.value)}</span><small className="mr-1 text-[9px] font-normal text-[#9aa69f]">{x.unit||"تومان"}</small></p></div>)}
    </div>

    <div className="mb-4 flex flex-wrap gap-1 rounded-xl border border-[#E3E8F0] bg-white p-1.5">
     {([{id:"overview",label:"نمای کلی",icon:CircleDollarSign},{id:"receipt",label:"دریافت‌ها",icon:ArrowDownToLine},{id:"payment",label:"پرداخت‌ها",icon:ArrowUpFromLine},{id:"ledger",label:"دفتر حساب مشتریان",icon:BookOpen}] as const).map(x=><button key={x.id} onClick={()=>changeTab(x.id)} className={`flex items-center gap-1.5 rounded-lg px-3 py-2 text-[10px] font-semibold ${tab===x.id?"bg-[#eaf3ee] text-[#285c42]":"text-[#7f8d84] hover:bg-[#f7faf8]"}`}><x.icon size={13}/>{x.label}</button>)}
    </div>

    {tab==="ledger"?<div className="grid items-start gap-4 xl:grid-cols-[290px_minmax(0,1fr)]">
      <section className="rounded-2xl border border-[#E3E8F0] bg-white p-4"><h2 className="mb-3 text-[12px] font-bold text-[#263957]">انتخاب مشتری</h2><div className="space-y-1">{customers.map(c=><button key={c} onClick={()=>setLedgerCustomer(c)} className={`flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-right text-[10px] ${ledgerCustomer===c?"bg-[#EDF9F5] font-bold text-[#315e47]":"text-[#68776d] hover:bg-[#f8faf9]"}`}><Users size={14}/>{c}</button>)}</div></section>
      <div className="space-y-4"><section className="rounded-2xl border border-[#E3E8F0] bg-white p-4 sm:p-5"><div className="flex flex-wrap items-center justify-between gap-2"><div><h2 className="text-[13px] font-bold text-[#263957]">{ledgerCustomer}</h2><p className="mt-1 text-[9px] text-[#98a39d]">دفتر معین مشتری · واحد پول: تومان</p></div><span className="rounded-lg bg-[#fff8ed] px-3 py-2 text-[9px] font-bold text-[#a9793e]">مانده بدهکار: {money(ledgerBalance)}</span></div><div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3"><div className="rounded-lg bg-[#f8faf9] p-3"><p className="text-[9px] text-[#98a39d]">تعداد فاکتور</p><b className="mt-1 block text-[15px] text-[#344b3b]">{fa(ledgerInvoices.length)}</b></div><div className="rounded-lg bg-[#f8faf9] p-3"><p className="text-[9px] text-[#98a39d]">جمع فروش</p><b className="mt-1 block text-[14px] text-[#344b3b]">{fa(ledgerInvoices.reduce((s,i)=>s+i.total,0))}</b></div><div className="col-span-2 rounded-lg bg-[#f8faf9] p-3 sm:col-span-1"><p className="text-[9px] text-[#98a39d]">جمع دریافت</p><b className="mt-1 block text-[14px] text-[#107E60]">{fa(ledgerTx.reduce((s,t)=>s+t.amount,0))}</b></div></div></section>
       <section className="overflow-hidden rounded-2xl border border-[#E3E8F0] bg-white"><div className="border-b border-[#edf1ee] px-4 py-3"><h3 className="text-[11px] font-bold text-[#263957]">گردش حساب مشتری</h3><p className="mt-0.5 text-[9px] text-[#98a39d]">فاکتورها و دریافت‌های تخصیص‌یافته</p></div><div className="overflow-x-auto"><table className="w-full min-w-[650px] text-right"><thead className="bg-[#fafcfb] text-[9px] text-[#96a29b]"><tr><th className="px-3 py-3">تاریخ</th><th className="px-3 py-3">شرح</th><th className="px-3 py-3">شماره مرجع</th><th className="px-3 py-3">بدهکار</th><th className="px-3 py-3">بستانکار</th><th className="px-3 py-3">مانده</th></tr></thead><tbody>
       {ledgerInvoices.map(inv=><tr key={inv.id} className="border-t border-[#f0f3f1] text-[9px]"><td className="px-3 py-3">{inv.date}</td><td className="px-3 py-3 font-semibold text-[#53665a]">صدور فاکتور فروش</td><td className="px-3 py-3 numeric">{inv.id}</td><td className="px-3 py-3 numeric">{fa(inv.total)}</td><td className="px-3 py-3">—</td><td className="px-3 py-3 numeric">{fa(inv.total-inv.paid)}</td></tr>)}
       {ledgerTx.map(tx=><tr key={tx.id} className="border-t border-[#f0f3f1] text-[9px]"><td className="px-3 py-3">{tx.date}</td><td className="px-3 py-3 font-semibold text-[#107E60]">دریافت وجه</td><td className="px-3 py-3 numeric">{tx.id}</td><td className="px-3 py-3">—</td><td className="px-3 py-3 numeric">{fa(tx.amount)}</td><td className="px-3 py-3 numeric">—</td></tr>)}
       </tbody></table></div><div className="border-t border-[#edf1ee] bg-[#fbfcfb] px-4 py-3 text-[9px] text-[#87948c]">این گردش نمونه‌ای است؛ دفتر حساب واقعی باید بر اساس ردیف‌های سند قطعی و تخصیص‌های دریافت ساخته شود.</div></section>
      </div>
     </div>:<div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_290px]">
      <section className="overflow-hidden rounded-2xl border border-[#E3E8F0] bg-white">
       <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#edf1ee] px-4 py-4"><div><h2 className="text-[12px] font-bold text-[#263957]">{tab==="receipt"?"فهرست دریافت‌ها":tab==="payment"?"فهرست پرداخت‌ها":"آخرین تراکنش‌ها"}</h2><p className="mt-0.5 text-[9px] text-[#98a39d]">رسیدها و پرداخت‌های ثبت‌شده در دوره جاری</p></div><div className="flex gap-2"><button onClick={()=>openNew(tab==="payment"?"payment":"receipt")} className="flex h-8 items-center gap-1 rounded-lg bg-[#16B887] px-3 text-[9px] font-bold text-white"><Plus size={12}/> ثبت جدید</button></div></div>
       <div className="flex flex-wrap gap-2 border-b border-[#edf1ee] px-4 py-3"><div className="relative min-w-[190px] flex-1"><Search size={13} className="absolute right-2.5 top-2.5 text-[#9aa69f]"/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="جست‌وجوی شماره، طرف حساب یا پیگیری" className="h-8 w-full rounded-lg border border-[#E3E8F0] pr-8 pl-2 text-[9px] outline-none"/></div><select value={statusFilter} onChange={e=>setStatusFilter(e.target.value)} className="h-8 rounded-lg border border-[#E3E8F0] bg-white px-2 text-[9px]"><option>همه</option><option>ثبت‌شده</option><option>در انتظار</option></select></div>
       <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-right"><thead className="bg-[#fafcfb] text-[9px] text-[#96a29b]"><tr><th className="px-3 py-3">شناسه</th><th className="px-3 py-3">طرف حساب</th><th className="px-3 py-3">تاریخ</th><th className="px-3 py-3">روش / حساب</th><th className="px-3 py-3">شماره پیگیری</th><th className="px-3 py-3">مبلغ</th><th className="px-3 py-3">وضعیت</th></tr></thead><tbody>{visible.map(t=><tr key={t.id} className="border-t border-[#f0f3f1] text-[9px]"><td className="px-3 py-3 font-semibold text-[#52675a] numeric">{t.id}</td><td className="px-3 py-3">{t.party}{t.invoice&&<p className="mt-0.5 text-[8px] text-[#9aa69f]">{t.invoice}</p>}</td><td className="px-3 py-3">{t.date}</td><td className="px-3 py-3">{t.method}<p className="mt-0.5 text-[8px] text-[#9aa69f]">{t.account}</p></td><td className="px-3 py-3 numeric">{t.ref||"—"}</td><td className={`px-3 py-3 font-bold numeric ${t.kind==="receipt"?"text-[#107E60]":"text-[#7184a9]"}`}>{fa(t.amount)}</td><td className="px-3 py-3"><span className={`rounded-md px-2 py-1 ${t.status==="ثبت‌شده"?"bg-[#EDF9F5] text-[#107E60]":"bg-[#fff8ed] text-[#a9793e]"}`}>{t.status}</span></td></tr>)}</tbody></table></div>
       {visible.length===0&&<div className="p-8 text-center text-[10px] text-[#9aa69f]">تراکنشی مطابق جست‌وجو پیدا نشد.</div>}
      </section>
      <aside className="space-y-3"><section className="rounded-2xl border border-[#E3E8F0] bg-white p-4"><h3 className="mb-3 text-[11px] font-bold text-[#263957]">مانده فاکتورهای باز</h3>{openInvoices.map(i=><div key={i.id} className="border-b border-[#f0f3f1] py-2 last:border-0"><div className="flex justify-between gap-2"><span className="text-[9px] font-semibold text-[#586b5e]">{i.customer}</span><span className="text-[9px] font-bold text-[#a9793e] numeric">{fa(i.total-i.paid)}</span></div><div className="mt-1 flex justify-between text-[8px] text-[#9aa69f]"><span className="numeric">{i.id}</span><span>سررسید {i.due}</span></div></div>)}</section><section className="rounded-xl border border-[#e1ebe4] bg-[#f8fbf8] p-3"><div className="flex items-center gap-2 text-[#4c7958]"><BookOpen size={14}/><b className="text-[9px]">منطق ثبت دریافت</b></div><p className="mt-1 text-[9px] leading-5 text-[#78877d]">بدهکار بانک / صندوق / اسناد دریافتنی، بستانکار حساب‌های دریافتنی مشتری. دریافت باید به یک یا چند فاکتور تخصیص یابد.</p></section><section className="rounded-xl border border-[#E3E8F0] bg-white p-3"><div className="flex items-center gap-2 text-[#6b7b71]"><Landmark size={14}/><b className="text-[9px]">اتصال به بانک و صندوق</b></div><p className="mt-1 text-[9px] leading-5 text-[#98a39d]">در نسخه Backend، هر تراکنش بانکی باید شناسه حساب بانکی و مرجع گردش بانکی داشته باشد.</p><Link href="/banking" className="mt-2 inline-flex items-center gap-1 text-[9px] font-bold text-[#107E60]">رفتن به بانک و صندوق <ArrowRight size={11}/></Link></section></aside>
     </div>}
    </div>
  </main>

  {showForm&&<div className="fixed inset-0 z-[80] flex items-center justify-center bg-[#13271e]/35 p-3" onMouseDown={e=>{if(e.target===e.currentTarget)setShowForm(false);}}><div className="max-h-[92vh] w-full max-w-[560px] overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl">
    <div className="mb-4 flex items-center justify-between"><div><h2 className="text-[14px] font-extrabold text-[#101C35]">{kind==="receipt"?"ثبت دریافت وجه از مشتری":"ثبت پرداخت به تأمین‌کننده"}</h2><p className="mt-1 text-[9px] text-[#9aa69f]">اطلاعات تراکنش و ارتباط با سند حسابداری</p></div><button onClick={()=>setShowForm(false)} className="rounded-lg p-2 text-[#87948c] hover:bg-[#F5F7FA]"><X size={17}/></button></div>
    <div className="grid gap-3 sm:grid-cols-2">
     <label className="grid gap-1.5 sm:col-span-2"><span className="text-[10px] font-semibold text-[#66756c]">{kind==="receipt"?"مشتری":"تأمین‌کننده"}</span><select value={party} onChange={e=>{setParty(e.target.value);if(kind==="receipt"){const match=invoices.find(i=>i.customer===e.target.value&&i.total>i.paid);if(match)setInvoiceId(match.id);}}} className="h-10 rounded-lg border border-[#E3E8F0] bg-white px-3 text-[10px]">{(kind==="receipt"?customers:suppliers).map(c=><option key={c}>{c}</option>)}</select></label>
     <label className="grid gap-1.5"><span className="text-[10px] font-semibold text-[#66756c]">تاریخ تراکنش</span><input value={date} onChange={e=>setDate(e.target.value)} className="h-10 rounded-lg border border-[#E3E8F0] px-3 text-[10px]"/></label>
     <label className="grid gap-1.5"><span className="text-[10px] font-semibold text-[#66756c]">مبلغ (تومان)</span><input value={amount} onChange={e=>setAmount(e.target.value)} dir="ltr" inputMode="numeric" placeholder="مبلغ" className="h-10 rounded-lg border border-[#E3E8F0] px-3 text-left text-[11px]"/></label>
     <label className="grid gap-1.5"><span className="text-[10px] font-semibold text-[#66756c]">روش تراکنش</span><select value={method} onChange={e=>{setMethod(e.target.value);if(e.target.value==="چک")setAccount(kind==="receipt"?"اسناد دریافتنی":"اسناد پرداختنی");else setAccount("بانک ملت");}} className="h-10 rounded-lg border border-[#E3E8F0] bg-white px-3 text-[10px]"><option>واریز بانکی</option><option>نقدی</option><option>کارت‌خوان</option><option>چک</option></select></label>
     <label className="grid gap-1.5"><span className="text-[10px] font-semibold text-[#66756c]">حساب مقصد / مبدأ</span><select value={account} onChange={e=>setAccount(e.target.value)} className="h-10 rounded-lg border border-[#E3E8F0] bg-white px-3 text-[10px]">{(method==="چک"?[kind==="receipt"?"اسناد دریافتنی":"اسناد پرداختنی"]:["بانک ملت","بانک تجارت","بانک ملی","صندوق اصلی"]).map(a=><option key={a}>{a}</option>)}</select></label>
     {kind==="receipt"&&<label className="grid gap-1.5 sm:col-span-2"><span className="text-[10px] font-semibold text-[#66756c]">تخصیص به فاکتور باز</span><select value={invoiceId} onChange={e=>setInvoiceId(e.target.value)} className="h-10 rounded-lg border border-[#E3E8F0] bg-white px-3 text-[10px]">{invoices.filter(i=>i.customer===party&&i.total>i.paid).map(i=><option key={i.id} value={i.id}>{i.id} · مانده {fa(i.total-i.paid)} تومان</option>)}</select><span className="text-[9px] text-[#9aa69f]">مانده فاکتور انتخابی: {money(remaining)}</span></label>}
     <label className="grid gap-1.5 sm:col-span-2"><span className="text-[10px] font-semibold text-[#66756c]">شماره پیگیری / شناسه بانکی / چک</span><input value={ref} onChange={e=>setRef(e.target.value)} dir="ltr" placeholder="اختیاری" className="h-10 rounded-lg border border-[#E3E8F0] px-3 text-left text-[10px]"/></label>
     <label className="grid gap-1.5 sm:col-span-2"><span className="text-[10px] font-semibold text-[#66756c]">شرح تراکنش</span><textarea value={note} onChange={e=>setNote(e.target.value)} rows={2} placeholder="توضیحات تکمیلی..." className="rounded-lg border border-[#E3E8F0] px-3 py-2 text-[10px] outline-none"/></label>
    </div>
    <div className="mt-4 rounded-lg bg-[#f5f9f6] p-3 text-[9px] leading-6 text-[#718078]">{kind==="receipt"?"سند پیشنهادی: بدهکار بانک / صندوق / اسناد دریافتنی، بستانکار حساب دریافتنی مشتری.":"سند پیشنهادی: بدهکار حساب پرداختنی تأمین‌کننده، بستانکار بانک / صندوق / اسناد پرداختنی."}</div>
    <div className="mt-4 flex justify-end gap-2"><button onClick={()=>setShowForm(false)} className="h-9 rounded-lg border border-[#e3eae5] px-4 text-[9px] text-[#77857c]">انصراف</button><button onClick={saveTransaction} disabled={parse(amount)<=0||(kind==="receipt"&&(!selectedInvoice||parse(amount)>remaining))} className="flex h-9 items-center gap-1.5 rounded-lg bg-[#16B887] px-4 text-[9px] font-bold text-white disabled:opacity-40"><Save size={13}/> ثبت تراکنش</button></div>
   </div></div>}
  {toast&&<div className="fixed bottom-5 left-5 z-[100] max-w-[min(440px,calc(100vw-40px))] rounded-xl bg-[#203e30] px-4 py-3 text-[10px] leading-6 text-white shadow-xl">{toast}</div>}
 </div>;
}
