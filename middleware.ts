import { NextRequest, NextResponse } from "next/server";
const protectedRoots=["/finance","/dashboard","/accounting","/sales","/purchases","/expenses","/income","/receivables","/banking","/reports","/people","/assistant","/settings","/ledger-control","/companies","/setup","/data-import"];
// Preserve the public request host; Next's internal URL can use localhost.
function redirect(request:NextRequest,location:string){
 const url=new URL(location,request.url),host=request.headers.get("host");
 if(host&&/^[A-Za-z0-9.:[\]-]+$/.test(host))url.host=host;
 return NextResponse.redirect(url);
}
export async function middleware(request:NextRequest){
  if (request.method !== "GET" && request.method !== "HEAD") return NextResponse.next();
  const path=request.nextUrl.pathname;
  const protectedPage=protectedRoots.some(root=>path===root||path.startsWith(`${root}/`));
  const authPage=path==="/login"||path==="/register";
  if(!protectedPage&&!authPage)return NextResponse.next();
  const cookieName=process.env.AUTH_COOKIE_NAME||"hesabyar_session";
  const token=request.cookies.get(cookieName)?.value;
  let valid=false,activeCompany:string|null=null,invalid=false;
  if(token){
    try{
      const response=await fetch(`${process.env.FASTAPI_INTERNAL_URL||"http://127.0.0.1:8000"}/api/v1/auth/me`,{headers:{Cookie:request.headers.get("cookie")||""},cache:"no-store",signal:AbortSignal.timeout(5000)});
      if(response.status===401)invalid=true;
      else if(!response.ok)return new NextResponse("ارتباط با سرویس برقرار نیست؛ دوباره تلاش کنید.",{status:503});
      else{const me=await response.json();valid=true;activeCompany=me.active_company_id;}
    }catch{return new NextResponse("سرویس در دسترس نیست؛ اجرای سرور پایتون را بررسی کنید.",{status:503});}
  }
  let result=NextResponse.next();
  if(protectedPage&&!valid)result=redirect(request,"/login?next="+encodeURIComponent(path+request.nextUrl.search));
  else if(protectedPage&&valid&&!activeCompany&&path!=="/companies"&&path!=="/setup"&&path!=="/settings/security")result=redirect(request,"/companies");
  else if(authPage&&valid)result=redirect(request,activeCompany?"/dashboard":"/companies");
  if(invalid){result.cookies.delete(cookieName);result.cookies.delete("hesabyar_active_company");}
  return result;
}
export const config={matcher:["/((?!_next/static|_next/image|favicon.ico|fonts/|static/|api/).*)"]};
