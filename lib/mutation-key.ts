// One key survives an ambiguous network failure. Success or a definitive validation
// response ends the operation. Two deliberately separate successful posts get new keys.
const pending=new Map<string,string>();
export function mutationKey(scope:string,init:RequestInit,headers:Headers):string|null{
 if((init.method||"GET").toUpperCase()!=="POST"||!/(?:finance\/(?:documents|payments|expenses|income|invoices\/(?:sale|purchase))|ledger\/(?:documents|opening))$/.test(scope.split("?")[0]))return null;
 if(headers.has("Idempotency-Key"))return null;
 const identity=scope+"\n"+String(init.body||"");
 if(!pending.has(identity))pending.set(identity,crypto.randomUUID());
 headers.set("Idempotency-Key",pending.get(identity)!);return identity;
}
export function finishMutation(identity:string|null,status:number){if(identity&&(status<500&&![408,429].includes(status)))pending.delete(identity);}
