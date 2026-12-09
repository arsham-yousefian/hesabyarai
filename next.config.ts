import type { NextConfig } from "next";
const nextConfig:NextConfig={reactStrictMode:true,async rewrites(){
 const backend=process.env.FASTAPI_INTERNAL_URL??"http://127.0.0.1:8000";
 // Legacy routes use the Python workspace so the same ledger, units and permissions apply.
 const roots=["dashboard","accounting","sales","purchases","expenses","income","receivables","banking","reports","people","assistant","ledger-control","login","register","logout","forgot-password","reset-password","setup","data-import","support","health","ready","try-demo","static"];
 return {beforeFiles:[{source:"/settings/security",destination:`${backend}/settings/security`},{source:"/settings",destination:`${backend}/settings`},{source:"/openapi.json",destination:`${backend}/openapi.json`},{source:"/docs/:path*",destination:`${backend}/docs/:path*`},{source:"/api/v1/:path*",destination:`${backend}/api/v1/:path*`},...roots.map(root=>({source:`/${root}/:path*`,destination:`${backend}/${root}/:path*`}))],afterFiles:[],fallback:[]};
}};
export default nextConfig;
