"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowRight, Plus, Trash2, Save, Send, Sparkles, CalendarDays,
  Paperclip, ChevronDown, CheckCircle2, AlertTriangle, Info,
  FileText, Calculator, RotateCcw, Search, WandSparkles, UserRound,
  Receipt, Wallet, Landmark, BookOpen, ArrowDownToLine, CircleDollarSign
} from "lucide-react";
import { Header, Sidebar } from "@/components/WorkspacePage";

type ItemLine={id:number;title:string;description:string;qty:string;unit:string;price:string;discount:string;account:string};
const incomeAccounts=[
  {code:"401",name:"درآمد فروش کالا"},
  {code:"402",name:"درآمد ارائه خدمات"},
  {code:"403",name:"درآمد اشتراک و پشتیبانی"}
];
const customers=[
  {name:"شرکت داده‌پردازان",nationalId:"۱۰۱۰۳۴۵۶۷۸۹",phone:"۰۲۱-۸۸۷۷۱۲۳۴",address:"تهران، خیابان ولیعصر"},
  {name:"رایان سیستم",nationalId:"۱۰۱۰۲۲۳۳۴۴۵",phone:"۰۲۱-۴۴۲۲۱۰۰۰",address:"تهران، شهرک غرب"},
  {name:"گروه فناوری نوین",nationalId:"۱۰۱۰۹۸۷۶۵۴۳",phone:"۰۲۱-۲۲۱۱۰۰۰۰",address:"کرج، عظیمیه"}
];
const faDigits=(v:string)=>v.replace(/[۰-۹]/g,d=>String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).replace(/[٠-٩]/g,d=>String("٠١٢٣٤٥٦٧٨٩".indexOf(d)));
const num=(v:string)=>Number(faDigits(v).replace(/[,\s٬]/g,""))||0;
const fmt=(n:number)=>new Intl.NumberFormat("fa-IR").format(Math.round(n));
const money=(n:number)=>`${fmt(n)} تومان`;
function Field({label,children,hint}:{label:string;children:React.ReactNode;hint?:string}) {
 return <label className="grid gap-1.5"><span className="text-[10px] font-semibold text-[#66756c]">{label}</span>{children}{hint&&<span className="text-[9px] text-[#9aa69f]">{hint}</span>}</label>;
}
export default function SalesInvoicePage(){
 const [mobileOpen,setMobileOpen]=useState(false);
 const [customer,setCustomer]=useState(customers[0].name);
 const [invoiceDate,setInvoiceDate]=useState("۱۴۰۵/۱۱/۱۸");
 const [dueDate,setDueDate]=useState("۱۴۰۵/۱۲/۱۸");
 const [invoiceNo,setInvoiceNo]=useState("INV-1405-0249");
 const [reference,setReference]=useState("");
 const [taxRate,setTaxRate]=useState("۰");
 const [discountTotal,setDiscountTotal]=useState("۰");
 const [description,setDescription]=useState("ارائه خدمات توسعه و پشتیبانی نرم‌افزار");
 const [lines,setLines]=useState<ItemLine[]>([
  {id:1,title:"توسعه ماژول مدیریت کاربران",description:"طراحی، پیاده‌سازی و تحویل ماژول",qty:"۱",unit:"خدمت",price:"۵۰۰۰۰۰۰۰",discount:"۰",account:"402"},
  {id:2,title:"پشتیبانی فنی ماهانه",description:"پشتیبانی و نگهداری سامانه",qty:"۱",unit:"ماه",price:"۲۵۰۰۰۰۰۰",discount:"۰",account:"403"}
 ]);
 const [paid,setPaid]=useState("۰");
 const [paymentMethod,setPaymentMethod]=useState("واریز بانکی");
 const [bankAccount,setBankAccount]=useState("بانک ملت");
 const [paymentRef,setPaymentRef]=useState("");
 const [showCustomer,setShowCustomer]=useState(false);
 const [customerSearch,setCustomerSearch]=useState("");
 const [showAccounts,setShowAccounts]=useState<number|null>(null);
 const [accountSearch,setAccountSearch]=useState("");
 const [attachments,setAttachments]=useState<string[]>([]);
 const [showPosting,setShowPosting]=useState(false);
 const [toast,setToast]=useState("");

 const subtotal=useMemo(()=>lines.reduce((s,l)=>s+Math.max(0,num(l.qty))*Math.max(0,num(l.price)),0),[lines]);
 const itemDiscount=useMemo(()=>lines.reduce((s,l)=>s+Math.min(Math.max(0,num(l.discount)),Math.max(0,num(l.qty))*Math.max(0,num(l.price))),0),[lines]);
 const invoiceDiscount=Math.min(Math.max(0,num(discountTotal)),Math.max(0,subtotal-itemDiscount));
 const taxable=Math.max(0,subtotal-itemDiscount-invoiceDiscount);
 const tax=Math.round(taxable*Math.max(0,num(taxRate))/100);
 const total=taxable+tax;
 const paidValue=Math.min(Math.max(0,num(paid)),total);
 const outstanding=total-paidValue;
 const complete=customer.trim().length>0&&lines.length>0&&lines.every(l=>l.title.trim()&&num(l.qty)>0&&num(l.price)>=0&&l.account)&&total>0&&paidValue<=total;
 const selectedCustomer=customers.find(c=>c.name===customer)||customers[0];
 const notify=(m:string)=>{setToast(m);setTimeout(()=>setToast(""),3300);};
 const updateLine=(id:number,key:keyof ItemLine,value:string)=>setLines(old=>old.map(l=>l.id===id?{...l,[key]:value}:l));
 const addLine=()=>setLines(old=>[...old,{id:Math.max(0,...old.map(l=>l.id))+1,title:"",description:"",qty:"۱",unit:"عدد",price:"۰",discount:"۰",account:"402"}]);
 const removeLine=(id:number)=>setLines(old=>old.length>1?old.filter(l=>l.id!==id):old);
 const save=()=>notify("پیش‌نویس فاکتور به‌صورت نمایشی ذخیره شد؛ ذخیره دائمی پس از اتصال Backend فعال می‌شود.");
 const issue=()=>{if(!complete){notify("اطلاعات مشتری و ردیف‌های فاکتور را کامل کنید.");return;}notify("فاکتور برای صدور آماده است؛ ثبت قطعی و ایجاد سند حسابداری در Backend انجام خواهد شد.");};
 const addPayment=()=>{if(paidValue===0){notify("مبلغ دریافتی را وارد کنید.");return;}notify("دریافت ثبت‌شده در این نسخه نمایشی است؛ در نسخه متصل، سند دریافت و کاهش حساب دریافتنی ایجاد می‌شود.");};
 const applyDemo=()=>{setCustomer("شرکت داده‌پردازان");setDescription("ارائه خدمات توسعه و پشتیبانی نرم‌افزار");setLines([{id:1,title:"توسعه ماژول مدیریت کاربران",description:"طراحی، پیاده‌سازی و تحویل ماژول",qty:"۱",unit:"خدمت",price:"۵۰۰۰۰۰۰۰",discount:"۰",account:"402"},{id:2,title:"پشتیبانی فنی ماهانه",description:"پشتیبانی و نگهداری سامانه",qty:"۱",unit:"ماه",price:"۲۵۰۰۰۰۰۰",discount:"۰",account:"403"}]);setShowPosting(false);notify("اطلاعات نمونه اعمال شد.");};

 return <div className="min-h-screen bg-[#f5f7f6]">
  <Sidebar mobileOpen={mobileOpen} close={()=>setMobileOpen(false)}/>
  <main className="min-h-screen lg:mr-[248px]"><Header onMenu={()=>setMobileOpen(true)}/>
   <div className="mx-auto max-w-[1500px] px-4 pb-10 pt-5 sm:px-6 xl:px-8">
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
     <div><div className="mb-1 flex items-center gap-2 text-[10px] text-[#9aa69f]"><Link href="/sales" className="hover:text-[#397b5a]">فروش و فاکتورها</Link><span>/</span><span className="text-[#597165]">فاکتور فروش جدید</span></div><div className="flex items-center gap-2"><h1 className="text-[19px] font-extrabold text-[#24372d]">صدور فاکتور فروش</h1><span className="rounded-md bg-[#eef3fb] px-2 py-1 text-[9px] text-[#7186b2]">پیش‌نویس</span></div><p className="mt-1 text-[10px] text-[#89958e]">فاکتور، مانده مشتری و سند حسابداری مرتبط در یک گردش‌کار.</p></div>
     <div className="flex flex-wrap gap-2"><Link href="/sales" className="flex h-9 items-center gap-1.5 rounded-lg border border-[#e3eae5] bg-white px-3 text-[10px] text-[#66756c]"><ArrowRight size={14}/> بازگشت</Link><button onClick={save} className="flex h-9 items-center gap-1.5 rounded-lg border border-[#dce7df] bg-white px-3 text-[10px] font-semibold text-[#315e47]"><Save size={14}/> ذخیره پیش‌نویس</button><button onClick={issue} disabled={!complete} className="flex h-9 items-center gap-1.5 rounded-lg bg-[#1d5943] px-3.5 text-[10px] font-bold text-white disabled:opacity-40"><Send size={13}/> صدور فاکتور</button></div>
    </div>

    <div className="mb-4 grid grid-cols-2 gap-3 xl:grid-cols-4">
     {[{label:"جمع قبل از تخفیف",value:subtotal,color:"text-[#314b3d]",icon:Calculator},{label:"مالیات محاسبه‌شده",value:tax,color:"text-[#657ba7]",icon:Receipt},{label:"مبلغ نهایی فاکتور",value:total,color:"text-[#315e47]",icon:FileText},{label:"مانده حساب دریافتنی",value:outstanding,color:"text-[#b68140]",icon:Wallet}].map(x=><div key={x.label} className="rounded-xl border border-[#e8eeea] bg-white p-3.5"><div className="flex items-center gap-2 text-[#87948c]"><x.icon size={14}/><span className="text-[10px]">{x.label}</span></div><p className={`mt-2 text-[16px] font-extrabold ${x.color}`}><span className="numeric">{fmt(x.value)}</span><small className="mr-1 text-[9px] font-normal text-[#9aa69f]">تومان</small></p></div>)}
    </div>

    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_300px]">
     <div className="space-y-4">
      <section className="rounded-2xl border border-[#e8eeea] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)] sm:p-5">
       <div className="mb-4 flex items-center justify-between"><div><h2 className="text-[12px] font-bold text-[#2c3d33]">مشخصات فاکتور و مشتری</h2><p className="mt-0.5 text-[9px] text-[#98a39d]">اطلاعات هویتی و شرایط پرداخت</p></div><UserRound size={18} className="text-[#71927d]"/></div>
       <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Field label="شماره فاکتور"><input value={invoiceNo} onChange={e=>setInvoiceNo(e.target.value)} dir="ltr" className="h-10 rounded-lg border border-[#e6ede8] px-3 text-left text-[10px] outline-none focus:border-[#9dbba8]"/></Field>
        <Field label="تاریخ صدور"><div className="relative"><input value={invoiceDate} onChange={e=>setInvoiceDate(e.target.value)} dir="ltr" className="h-10 w-full rounded-lg border border-[#e6ede8] px-3 pl-9 text-left text-[10px] outline-none focus:border-[#9dbba8]"/><CalendarDays size={13} className="absolute left-3 top-3.5 text-[#94a198]"/></div></Field>
        <Field label="سررسید پرداخت"><div className="relative"><input value={dueDate} onChange={e=>setDueDate(e.target.value)} dir="ltr" className="h-10 w-full rounded-lg border border-[#e6ede8] px-3 pl-9 text-left text-[10px] outline-none focus:border-[#9dbba8]"/><CalendarDays size={13} className="absolute left-3 top-3.5 text-[#94a198]"/></div></Field>
        <Field label="شماره سفارش / مرجع"><input value={reference} onChange={e=>setReference(e.target.value)} placeholder="اختیاری" dir="ltr" className="h-10 rounded-lg border border-[#e6ede8] px-3 text-left text-[10px] outline-none focus:border-[#9dbba8]"/></Field>
       </div>
       <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_1fr]">
        <Field label="مشتری / طرف حساب"><div className="relative"><button onClick={()=>{setShowCustomer(!showCustomer);setCustomerSearch("");}} className="flex h-10 w-full items-center justify-between rounded-lg border border-[#e6ede8] px-3 text-[10px]"><span>{customer||"انتخاب مشتری..."}</span><ChevronDown size={13} className="text-[#94a198]"/></button>{showCustomer&&<div className="absolute right-0 top-11 z-30 w-full rounded-xl border border-[#e4ebe6] bg-white p-2 shadow-xl"><div className="relative mb-2"><Search size={13} className="absolute right-2.5 top-2.5 text-[#9aa69f]"/><input value={customerSearch} onChange={e=>setCustomerSearch(e.target.value)} placeholder="جست‌وجوی مشتری" className="h-8 w-full rounded-lg border border-[#e7ede9] pr-8 text-[9px] outline-none"/></div>{customers.filter(c=>c.name.includes(customerSearch)).map(c=><button key={c.name} onClick={()=>{setCustomer(c.name);setShowCustomer(false);}} className="block w-full rounded-md px-2 py-2 text-right text-[10px] hover:bg-[#f2f7f3]">{c.name}</button>)}</div>}</div></Field>
        <Field label="شرایط پرداخت"><select className="h-10 rounded-lg border border-[#e6ede8] bg-white px-3 text-[10px] outline-none focus:border-[#9dbba8]"><option>اعتباری – طبق سررسید</option><option>نقدی</option><option>نقدی و اعتباری</option></select></Field>
       </div>
       <div className="mt-3 grid gap-2 rounded-xl bg-[#f8faf9] p-3 sm:grid-cols-3"><div><p className="text-[9px] text-[#9aa69f]">شناسه ملی / اقتصادی (نمونه)</p><p className="mt-1 text-[10px] font-semibold text-[#56685d]">{selectedCustomer.nationalId}</p></div><div><p className="text-[9px] text-[#9aa69f]">شماره تماس</p><p className="mt-1 text-[10px] font-semibold text-[#56685d]">{selectedCustomer.phone}</p></div><div><p className="text-[9px] text-[#9aa69f]">نشانی</p><p className="mt-1 text-[10px] font-semibold text-[#56685d]">{selectedCustomer.address}</p></div></div>
      </section>

      <section className="overflow-visible rounded-2xl border border-[#e8eeea] bg-white shadow-[0_3px_14px_rgba(20,52,42,0.025)]">
       <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#edf1ee] px-4 py-4 sm:px-5"><div><h2 className="text-[12px] font-bold text-[#2c3d33]">اقلام و خدمات فاکتور</h2><p className="mt-0.5 text-[9px] text-[#98a39d]">هر ردیف به حساب درآمد مشخصی در دفتر کل نگاشت می‌شود.</p></div><button onClick={addLine} className="flex h-8 items-center gap-1.5 rounded-lg border border-[#dce7df] px-3 text-[9px] font-bold text-[#315e47]"><Plus size={13}/> افزودن قلم</button></div>
       <div className="scrollbar-thin overflow-x-auto"><table className="w-full min-w-[980px] text-right"><thead><tr className="bg-[#fafcfb] text-[9px] text-[#96a29b]"><th className="w-9 px-3 py-3 text-center">#</th><th className="px-3 py-3">شرح کالا / خدمت</th><th className="w-20 px-2 py-3">تعداد</th><th className="w-20 px-2 py-3">واحد</th><th className="w-32 px-2 py-3">قیمت واحد</th><th className="w-28 px-2 py-3">تخفیف ردیف</th><th className="w-36 px-2 py-3">حساب درآمد</th><th className="w-32 px-3 py-3">مبلغ ردیف</th><th className="w-10 px-2 py-3"></th></tr></thead><tbody>
        {lines.map((l,i)=>{const lineGross=num(l.qty)*num(l.price);const lineNet=Math.max(0,lineGross-num(l.discount));return <tr key={l.id} className="border-t border-[#f0f3f1] align-top"><td className="px-3 py-3 text-center text-[10px] text-[#9aa69f]">{fmt(i+1)}</td><td className="min-w-[210px] px-2 py-2"><input value={l.title} onChange={e=>updateLine(l.id,"title",e.target.value)} placeholder="عنوان قلم..." className="h-8 w-full rounded-md border border-[#e8eeea] px-2 text-[10px] outline-none focus:border-[#9dbba8]"/><input value={l.description} onChange={e=>updateLine(l.id,"description",e.target.value)} placeholder="توضیحات تکمیلی (اختیاری)" className="mt-1 h-7 w-full rounded-md border border-transparent bg-[#fafcfb] px-2 text-[9px] outline-none"/></td><td className="px-2 py-2"><input value={l.qty} onChange={e=>updateLine(l.id,"qty",e.target.value)} dir="ltr" inputMode="decimal" className="h-8 w-full rounded-md border border-[#e8eeea] px-2 text-left text-[10px]"/></td><td className="px-2 py-2"><input value={l.unit} onChange={e=>updateLine(l.id,"unit",e.target.value)} className="h-8 w-full rounded-md border border-[#e8eeea] px-2 text-[9px]"/></td><td className="px-2 py-2"><input value={l.price} onChange={e=>updateLine(l.id,"price",e.target.value)} dir="ltr" inputMode="numeric" className="h-8 w-full rounded-md border border-[#e8eeea] px-2 text-left text-[10px]"/></td><td className="px-2 py-2"><input value={l.discount} onChange={e=>updateLine(l.id,"discount",e.target.value)} dir="ltr" inputMode="numeric" className="h-8 w-full rounded-md border border-[#e8eeea] px-2 text-left text-[10px]"/></td><td className="relative px-2 py-2"><button onClick={()=>{setShowAccounts(showAccounts===l.id?null:l.id);setAccountSearch("");}} className="flex h-8 w-full items-center justify-between gap-1 rounded-md border border-[#e8eeea] px-2 text-[9px]"><span>{l.account} · {incomeAccounts.find(a=>a.code===l.account)?.name}</span><ChevronDown size={11}/></button>{showAccounts===l.id&&<div className="absolute left-2 top-10 z-20 w-52 rounded-lg border border-[#e4ebe6] bg-white p-1.5 shadow-xl"><input value={accountSearch} onChange={e=>setAccountSearch(e.target.value)} placeholder="جست‌وجوی حساب" className="mb-1 h-7 w-full rounded border border-[#e7ede9] px-2 text-[9px]"/>{incomeAccounts.filter(a=>(a.code+a.name).includes(accountSearch)).map(a=><button key={a.code} onClick={()=>{updateLine(l.id,"account",a.code);setShowAccounts(null);}} className="block w-full rounded px-2 py-2 text-right text-[9px] hover:bg-[#f2f7f3]">{a.code} · {a.name}</button>)}</div>}</td><td className="px-3 py-3 text-[10px] font-bold text-[#4c6555]"><span className="numeric">{fmt(lineNet)}</span></td><td className="px-2 py-2"><button onClick={()=>removeLine(l.id)} disabled={lines.length===1} className="rounded p-1.5 text-[#bd887b] hover:bg-[#fff3f0] disabled:opacity-25"><Trash2 size={13}/></button></td></tr>})}
       </tbody></table></div>
       <div className="border-t border-[#edf1ee] bg-[#fbfcfb] px-4 py-3 sm:px-5"><div className="mr-auto grid max-w-[360px] gap-2 text-[10px]"><div className="flex justify-between text-[#7d8b82]"><span>جمع اقلام</span><b className="numeric">{fmt(subtotal)}</b></div><div className="flex justify-between text-[#7d8b82]"><span>تخفیف اقلام</span><b className="numeric">{fmt(itemDiscount)}</b></div><div className="flex items-center justify-between gap-3"><span className="text-[#7d8b82]">تخفیف کل فاکتور</span><input value={discountTotal} onChange={e=>setDiscountTotal(e.target.value)} dir="ltr" className="h-7 w-32 rounded border border-[#e4ebe6] bg-white px-2 text-left text-[10px]"/></div><div className="flex items-center justify-between gap-3"><span className="text-[#7d8b82]">نرخ مالیات (%)</span><input value={taxRate} onChange={e=>setTaxRate(e.target.value)} dir="ltr" className="h-7 w-20 rounded border border-[#e4ebe6] bg-white px-2 text-left text-[10px]"/></div><div className="flex justify-between text-[#7d8b82]"><span>مبلغ مشمول مالیات</span><b className="numeric">{fmt(taxable)}</b></div><div className="flex justify-between text-[#7d8b82]"><span>مالیات محاسبه‌شده</span><b className="numeric">{fmt(tax)}</b></div><div className="mt-1 flex justify-between border-t border-[#e5ece7] pt-2 text-[12px] font-extrabold text-[#315e47]"><span>مبلغ نهایی</span><b className="numeric">{fmt(total)} تومان</b></div></div></div>
       <div className="mx-4 mb-4 flex items-start gap-2 rounded-lg bg-[#fff9ef] px-3 py-2 text-[9px] leading-5 text-[#9a825f] sm:mx-5"><Info size={13} className="mt-0.5 shrink-0"/> نرخ مالیات به‌صورت قابل تنظیم و با مقدار اولیه صفر قرار داده شده است؛ نرخ قانونی و معافیت‌ها باید بر اساس نوع فعالیت و مقررات جاری تأیید شوند.</div>
      </section>

      <section className="rounded-2xl border border-[#e8eeea] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)] sm:p-5">
       <div className="mb-3 flex items-center justify-between"><div><h2 className="text-[12px] font-bold text-[#2c3d33]">شرح و پیوست فاکتور</h2><p className="mt-0.5 text-[9px] text-[#98a39d]">توضیحات چاپی و مستندات مرتبط</p></div><Paperclip size={17} className="text-[#82958a]"/></div>
       <Field label="یادداشت قابل نمایش روی فاکتور"><textarea value={description} onChange={e=>setDescription(e.target.value)} rows={2} className="w-full resize-y rounded-lg border border-[#e6ede8] px-3 py-2 text-[10px] leading-6 outline-none focus:border-[#9dbba8]"/></Field>
       <label className="mt-3 flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-[#d8e4dc] bg-[#fbfdfb] px-3 py-3 text-[9px] text-[#597165]"><Paperclip size={14}/> افزودن فایل پیوست<input type="file" multiple className="hidden" onChange={e=>setAttachments(Array.from(e.target.files||[]).map(f=>f.name))}/></label>
       {attachments.length>0&&<div className="mt-2 flex flex-wrap gap-2">{attachments.map(f=><span key={f} className="rounded bg-[#f1f5f2] px-2 py-1 text-[9px] text-[#64756a]">{f}</span>)}</div>}
      </section>
      <section className="rounded-2xl border border-[#dfeae3] bg-[#f8fbf8] p-4 sm:p-5">
       <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><div className="flex items-center gap-2"><BookOpen size={16} className="text-[#4d8060]"/><h2 className="text-[12px] font-bold text-[#2c3d33]">پیش‌نمایش سند حسابداری مرتبط</h2></div><button onClick={()=>setShowPosting(!showPosting)} className="text-[9px] font-bold text-[#397b5a]">{showPosting?"بستن جزئیات":"مشاهده جزئیات ثبت"}</button></div>
       <p className="text-[9px] leading-6 text-[#78877d]">با صدور و قطعی‌شدن فاکتور، سیستم باید یک سند حسابداری متوازن ایجاد کند. این پیش‌نمایش، منطق مورد انتظار را نشان می‌دهد و هنوز سند واقعی در دفتر کل ثبت نمی‌کند.</p>
       {showPosting&&<div className="mt-3 overflow-x-auto rounded-lg border border-[#e2ebe5] bg-white"><table className="w-full min-w-[500px] text-right text-[9px]"><thead className="bg-[#f7faf8] text-[#8b9990]"><tr><th className="px-3 py-2">حساب</th><th className="px-3 py-2">شرح</th><th className="px-3 py-2">بدهکار</th><th className="px-3 py-2">بستانکار</th></tr></thead><tbody>
        <tr className="border-t border-[#edf1ee]"><td className="px-3 py-2 font-semibold">۱۱۰ · حساب‌های دریافتنی</td><td className="px-3 py-2">بدهی مشتری بابت فاکتور {invoiceNo}</td><td className="px-3 py-2 numeric">{fmt(total)}</td><td className="px-3 py-2">—</td></tr>
        {lines.map(l=><tr key={l.id} className="border-t border-[#edf1ee]"><td className="px-3 py-2">{l.account} · {incomeAccounts.find(a=>a.code===l.account)?.name}</td><td className="px-3 py-2">{l.title||"درآمد فروش"}</td><td className="px-3 py-2">—</td><td className="px-3 py-2 numeric">{fmt(Math.max(0,num(l.qty)*num(l.price)-num(l.discount))*(taxable/(subtotal-itemDiscount||1)))}</td></tr>)}
        {tax>0&&<tr className="border-t border-[#edf1ee]"><td className="px-3 py-2">۲۰۲ · مالیات پرداختنی</td><td className="px-3 py-2">مالیات فروش</td><td className="px-3 py-2">—</td><td className="px-3 py-2 numeric">{fmt(tax)}</td></tr>}
       </tbody><tfoot className="border-t border-[#dfe8e2] bg-[#f8faf8] font-bold"><tr><td colSpan={2} className="px-3 py-2">جمع سند</td><td className="px-3 py-2 numeric">{fmt(total)}</td><td className="px-3 py-2 numeric">{fmt(total)}</td></tr></tfoot></table></div>}
       <div className="mt-3 flex flex-wrap gap-2 text-[9px]"><span className="rounded-md bg-white px-2.5 py-1.5 text-[#607568]">نوع سند: فروش</span><span className="rounded-md bg-white px-2.5 py-1.5 text-[#607568]">طرف حساب: {customer}</span><span className="rounded-md bg-white px-2.5 py-1.5 text-[#607568]">وضعیت: پس از صدور، ثبت حسابداری</span></div>
      </section>
     </div>

     <aside className="space-y-3 xl:sticky xl:top-[84px]">
      <section className="rounded-2xl border border-[#e8eeea] bg-white p-4 shadow-[0_3px_14px_rgba(20,52,42,0.025)]">
       <div className="mb-3 flex items-center gap-2"><div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#edf5f0] text-[#397b5a]"><Wallet size={16}/></div><div><h3 className="text-[11px] font-bold text-[#2c3d33]">وضعیت دریافت وجه</h3><p className="text-[9px] text-[#9aa69f]">مدیریت حساب دریافتنی مشتری</p></div></div>
       <Field label="مبلغ دریافت‌شده تا این لحظه"><input value={paid} onChange={e=>setPaid(e.target.value)} dir="ltr" inputMode="numeric" className="h-10 w-full rounded-lg border border-[#e6ede8] px-3 text-left text-[11px] outline-none focus:border-[#9dbba8]"/></Field>
       <div className="mt-3 space-y-2 rounded-lg bg-[#f8faf9] p-3 text-[10px]"><div className="flex justify-between text-[#7d8b82]"><span>مبلغ فاکتور</span><b className="numeric">{fmt(total)}</b></div><div className="flex justify-between text-[#4e815f]"><span>دریافت‌شده</span><b className="numeric">{fmt(paidValue)}</b></div><div className="flex justify-between border-t border-[#e5ece7] pt-2 font-bold text-[#a9793e]"><span>مانده دریافتنی</span><b className="numeric">{fmt(outstanding)}</b></div></div>
       <Field label="روش دریافت"><select value={paymentMethod} onChange={e=>setPaymentMethod(e.target.value)} className="mt-3 h-9 w-full rounded-lg border border-[#e6ede8] bg-white px-2 text-[9px]"><option>واریز بانکی</option><option>نقدی</option><option>کارت‌خوان</option><option>چک</option></select></Field>
       {paymentMethod==="واریز بانکی"&&<Field label="حساب بانکی مقصد"><select value={bankAccount} onChange={e=>setBankAccount(e.target.value)} className="h-9 w-full rounded-lg border border-[#e6ede8] bg-white px-2 text-[9px]"><option>بانک ملت</option><option>بانک تجارت</option><option>بانک ملی</option></select></Field>}
       <Field label="شماره پیگیری / رسید"><input value={paymentRef} onChange={e=>setPaymentRef(e.target.value)} placeholder="اختیاری" className="h-9 w-full rounded-lg border border-[#e6ede8] px-2 text-[9px]"/></Field>
       <button onClick={addPayment} disabled={paidValue===0} className="mt-3 flex h-9 w-full items-center justify-center gap-2 rounded-lg border border-[#dce8df] text-[9px] font-bold text-[#397b5a] disabled:opacity-40"><ArrowDownToLine size={13}/> ثبت دریافت (نمایشی)</button>
      </section>
      <section className="rounded-2xl border border-[#e8eeea] bg-white p-4"><h3 className="mb-3 text-[11px] font-bold text-[#2c3d33]">گردش حساب دریافتنی</h3><div className="space-y-3"><div className="flex items-start gap-2"><div className="mt-0.5 h-2 w-2 rounded-full bg-[#6f927c]"/><div><p className="text-[9px] font-semibold text-[#52675a]">صدور فاکتور</p><p className="text-[9px] leading-5 text-[#9aa69f]">افزایش بدهی مشتری و حساب دریافتنی</p></div></div><div className="mr-[3px] h-4 border-r border-dashed border-[#d9e3dc]"/><div className="flex items-start gap-2"><div className="mt-0.5 h-2 w-2 rounded-full bg-[#8b9bb9]"/><div><p className="text-[9px] font-semibold text-[#52675a]">ثبت دریافت وجه</p><p className="text-[9px] leading-5 text-[#9aa69f]">کاهش مانده دریافتنی در مقابل افزایش بانک یا صندوق</p></div></div><div className="mr-[3px] h-4 border-r border-dashed border-[#d9e3dc]"/><div className="flex items-start gap-2"><div className="mt-0.5 h-2 w-2 rounded-full bg-[#d2a15d]"/><div><p className="text-[9px] font-semibold text-[#52675a]">تسویه کامل</p><p className="text-[9px] leading-5 text-[#9aa69f]">مانده حساب مشتری به صفر می‌رسد</p></div></div></div></section>
      <section className="rounded-xl border border-[#f0e6d8] bg-[#fffaf3] p-3"><div className="flex items-center gap-2 text-[#a9793e]"><Info size={14}/><b className="text-[9px]">اصل حسابداری</b></div><p className="mt-1 text-[9px] leading-5 text-[#9a825f]">صدور فاکتور: بدهکار حساب دریافتنی، بستانکار درآمد و مالیات پرداختنی. دریافت وجه: بدهکار بانک/صندوق، بستانکار حساب دریافتنی.</p></section>
      <button onClick={applyDemo} className="flex h-9 w-full items-center justify-center gap-2 rounded-lg border border-[#e3eae5] bg-white text-[9px] font-semibold text-[#77857c]"><Sparkles size={13}/> بازنشانی اطلاعات نمونه</button>
     </aside>
    </div>
    <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e5ece7] bg-white px-4 py-3"><div className="flex items-center gap-2 text-[9px] text-[#87948c]"><Info size={14}/> صدور فاکتور باید با ایجاد سند حسابداری و به‌روزرسانی مانده مشتری در یک تراکنش اتمیک انجام شود.</div><div className="flex gap-2"><button onClick={save} className="flex h-9 items-center gap-1.5 rounded-lg border border-[#e3eae5] px-3 text-[9px] text-[#77857c]"><Save size={13}/> ذخیره</button><button onClick={issue} disabled={!complete} className="flex h-9 items-center gap-1.5 rounded-lg bg-[#1d5943] px-4 text-[9px] font-bold text-white disabled:opacity-40"><Send size={13}/> صدور فاکتور</button></div></div>
   </div>
  </main>
  {toast&&<div className="fixed bottom-5 left-5 z-[90] max-w-[min(440px,calc(100vw-40px))] rounded-xl bg-[#203e30] px-4 py-3 text-[10px] leading-6 text-white shadow-xl">{toast}</div>}
 </div>;
}
