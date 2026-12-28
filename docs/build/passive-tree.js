/* docs/build/passive-tree.js — independent classic script */
(() => {
"use strict";
const rev="1a72b08b75823aae3110523a81f164a99511e7e7";
const base="https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/"+rev+"/";
const colors=["#ffd580","#ff7474","#65e39b","#75baff"];
const labels=["공통","I","II","III"];
function check(ok,m="패시브 계획 형식 오류"){if(!ok)throw Error(m)}
const empty=(job="Duelist",third=false)=>({v:1,rev,job,third,sets:[[],[],[],[]]});
const jobs="Marauder Witch Ranger Duelist Shadow Templar Warrior Sorceress Huntress Mercenary Monk Druid".split(" ");
function read(p){
 if(p==null)return null;
 check((p.v===1||p.v===2)&&p.rev===rev,"다른 트리 버전입니다. 원본을 보존하세요.");
 check(Object.keys(p).sort().join()===(p.v===2?"budget,job,rev,sets,third,v":"job,rev,sets,third,v")&&jobs.includes(p.job));
 if(p.v===2)checkBudget(p);
 check(typeof p.third==="boolean"&&(!p.third||p.job==="Duelist"));
 check(Array.isArray(p.sets)&&p.sets.length===4);
 for(const a of p.sets)check(Array.isArray(a)&&a.length<=5629&&new Set(a).size===a.length&&
   a.every(k=>typeof k==="string"&&/^(0|[1-9]\d{0,4})$/.test(k)&&+k<=65535));
 check(p.third||!p.sets[3].length);
 check(!p.sets.slice(1).flat().some(k=>p.sets[0].includes(k)));
 return structuredClone(p);
}
function graph(d,job){
 const ci=d.classes.findIndex(c=>c.name===job);
 check(ci>=0,"직업 불일치");
 const pairs=d.classes[ci].overridePairs||{}, nodes=new Map(), edges=[], starts=[];
 for(const [k,a] of Object.entries(d.nodes)){
  if(k==="root")continue;
  check(String(a.skill)===k&&Number.isFinite(a.x)&&Number.isFinite(a.y)&&
    Array.isArray(a.in)&&Array.isArray(a.out),"좌표 또는 ID 오류 "+k);
  const alt=pairs[k], b=alt==null?null:d.skillOverrides?.[alt];
  const n={...a,k,near:[],display:b||a,missing:alt!=null&&!b};
  if(a.classStartIndex?.includes(ci))starts.push(k);
  nodes.set(k,n);
 }
 check(starts.length===1,"시작점 불일치");
 const start=starts[0];
 for(const a of nodes.values()){
  for(const k of a.in)check(nodes.get(k)?.out.includes(a.k),"in 오류 "+k);
  for(const k of a.out){
   const b=nodes.get(k);
   check(b?.in.includes(a.k),"out 오류 "+k);
   if(a===b)continue;
   const c=a.connections?.find(o=>o.to===k);
   edges.push([a,b,c]);
   if(a.hideConnection||b.hideConnection)continue;
   a.near.push(k); b.near.push(a.k);
  }
 }
 return {nodes,edges,start,job};
}
function allowed(n,i){
 return !!n&&![n,n.display].some(a=>a.ascendancyId||a.isAscendancyStart||a.classStartIndex||
  a.isMastery||a.isBlighted||a.unlockConstraint||a.isMultipleChoice||a.isMultipleChoiceVariant||
  a.isMultipleChoiceOption||a.isFree||a.hideConnection||a.missing||
  (i&&(a.isKeystone||a.isJewelSocket)));
}
function active(g,p,i){return new Set([g.start,...p.sets[0],...p.sets[i]])}
function validate(g,p){
 read(p); check(p.job===g.job);
 for(let i=0;i<(p.third?4:3);i++){
  for(const k of p.sets[i])check(allowed(g.nodes.get(k),i),"미지원 또는 알 수 없는 ID "+k);
  const rest=active(g,p,i),q=[g.start];rest.delete(g.start);
  for(const k of q)for(const j of g.nodes.get(k).near)if(rest.delete(j))q.push(j);
  check(!rest.size,labels[i]+" 경로 단절 · 끝 노드부터 해제하세요.");
 }
 return p;
}
// Multi-source BFS. Shared nodes never depend on a set-only bridge.
function route(g,p,i,k){
 validate(g,p);
 check(Number.isInteger(i)&&i>=0&&i<=(p.third?3:2),"비활성 세트");
 const next=structuredClone(p), a=next.sets[i], path=[];
 if(a.includes(k)){
  a.splice(a.indexOf(k),1);
  return {next:validate(g,next),path:[k],remove:true};
 }
 const foreign=new Set(p.sets.flatMap((a,j)=>j===i?[]:a));
 // The common tree remains an eligible starting frontier for any set.
 check(!foreign.has(k),"이미 다른 범위에 배분된 노드입니다. 공통 경로를 검토하세요.");
 check(!foreign.has(k)&&allowed(g.nodes.get(k),i),"해당 모드에서 배분 불가");
 const q=[...active(g,p,i)], prev=new Map(q.map(x=>[x,null]));
 for(const x of q){
  if(prev.has(k))break;
  for(const j of g.nodes.get(x).near){
   if(prev.has(j)||foreign.has(j)||!allowed(g.nodes.get(j),i))continue;
   prev.set(j,x);q.push(j);
  }
 }
 check(prev.has(k),"허용된 연결 경로 없음");
 for(let j=k;prev.get(j)!=null;j=prev.get(j))path.unshift(j);
 a.push(...path);
 return {next:validate(g,next),path,remove:false};
}
// Confirmed inputs. total already includes campaign and any granted normal points.
function withBudget(p,total,campaign,third=false,hunter=false,boon=false){
 return read({...read(p),v:2,third,budget:{total,campaign,hunter,boon}});
}
function checkBudget(p){
 const b=p.budget;
 check(b&&Object.keys(b).sort().join()==="boon,campaign,hunter,total","예산 형식 오류");
 check(Number.isSafeInteger(b.total)&&b.total>=0,"총점은 0 이상 정수");
 check(Number.isInteger(b.campaign)&&b.campaign>=0&&b.campaign<=24,"캠페인은 0~24");
 check(typeof b.boon==="boolean"&&typeof b.hunter==="boolean","보유 확인값 오류");
 check(!b.hunter||p.job==="Mercenary","Weapon Master는 Mercenary 전용");
 check(b.total>=b.campaign+Number(b.boon),"총점에 캠페인·추가 보상이 포함되어야 합니다");
}
function points(p){
 read(p);
 const main=p.sets[0].length, counts=p.sets.slice(1,p.third?4:3).map(a=>a.length);
 const high=Math.max(...counts), used=main+high;
 const ids=p.sets.slice(1).flat(), overlap=ids.length-new Set(ids).size;
 const issues=[];
 if(overlap)issues.push("세트 간 동일 ID 중복 "+overlap+"건 · 기존 배분 검토");
 if(p.v===1)return {main,counts,used,issues:[...issues,"총점·캠페인 획득량 미확인"],sets:[]};
 const {total,campaign,hunter,boon}=p.budget;
 const conversion=p.third?6:hunter?100:0;
 const cap=campaign+conversion+Number(boon), free=total-used;
 if(free<0)issues.push("공유 총점 "+(-free)+" 초과");
 const sets=counts.map((n,j)=>{
  if(n>cap)issues.push(labels[j+1]+" 한도 "+(n-cap)+" 초과");
  return {n,cap,paidRoom:Math.max(0,Math.min(cap,high)-n),
   room:Math.max(0,Math.min(cap,total-main)-n)};
 });
 return {main,counts,used,total,cap,free,conversion,sets,issues};
}
function summary(p){
 const a=points(p);
 const lines=["계획 사용 "+a.used+(p.v===2?" / "+a.total+" · 공통 여유 "+Math.max(0,a.free)+" · 전환 "+a.conversion:" (잠정)")];
 if(!a.issues.length)a.sets.forEach((s,j)=>lines.push(labels[j+1]+" "+s.n+"/"+s.cap+
   " · 추가 가능 "+s.room+" (총점 추가 차감 없이 "+s.paidRoom+")"));
 return lines.concat(a.issues).join("  |  ");
}
function change(g,p,i,k){
 const candidate=route(g,p,i,k);
 const before=points(p),after=points(candidate.next);
 if(!candidate.remove){
  check(!before.issues.length,before.issues.join(" / "));
  check(!after.issues.length,after.issues.join(" / "));
 }
 return {...candidate,delta:after.used-before.used};
}
function zoom(v,x,y,f){
 const s=Math.max(.002,Math.min(4,v.s*f));
 return {s,x:x-(x-v.x)*s/v.s,y:y-(y-v.y)*s/v.s};
}
function pan(v,x,y){return {...v,x:v.x+x,y:v.y+y}}
async function get(path){
 const r=await fetch(base+path,{credentials:"omit",referrerPolicy:"no-referrer",signal:AbortSignal.timeout(25000)});
 check(r.ok,path+" HTTP "+r.status);return r;
}
async function load(){
 const bytes=new Uint8Array(await (await get("data.json")).arrayBuffer());
 check(bytes.length===5366995,"파일 길이 오류");
 const header=new TextEncoder().encode("blob "+bytes.length+"\0");
 const buf=new Uint8Array(header.length+bytes.length);buf.set(header);buf.set(bytes,header.length);
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-1",buf)),b=>b.toString(16).padStart(2,"0")).join("");
 check(hash==="9a58e4a3e7b6166a2d0a07706c6a8f3d3f4dfe78","Git blob 불일치");
 const d=JSON.parse(new TextDecoder().decode(bytes));
 check(d.tree==="Default"&&Object.keys(d.nodes).length===5630&&Object.keys(d.groups).length===2054&&
 d.nodes["50042"].ascendancyId==="Duelist1"&&d.nodes["50042"].weaponPassivePointsGranted===6&&d.nodes["50042"].passivePointsGranted===-6&&
 d.nodes["8272"].ascendancyId==="Mercenary2"&&d.nodes["8272"].weaponPassivePointsGranted===100&&d.nodes["8272"].passivePointsGranted===-100,"스냅샷 오류");
 return d;
}
async function atlas(name){
 const path="assets/"+name;
 const {frames,meta}=await (await get(path+".json")).json();
 check(meta.image===name+".webp","아틀라스 이름 오류");
 const image=await createImageBitmap(await (await get(path+".webp")).blob());
 check(image.width===meta.size.w&&image.height===meta.size.h&&Object.values(frames).every(({frame:f})=>
 [f.x,f.y,f.w,f.h].every(Number.isInteger)&&f.x>=0&&f.y>=0&&f.w>0&&f.h>0&&
 f.x+f.w<=image.width&&f.y+f.h<=image.height),"프레임 범위 오류");
 return {image,frames};
}
function sprite(n,on){
 if(n.isMastery)return ["mastery-effect-disabled","masteryEffectInactive:"+n.activeEffectImage];
 const a=n.display;
 return [on?"skills":"skills-disabled",(a.isKeystone?"keystone":a.isNotable?"notable":"normal")+
 (on?"Active:":"Inactive:")+a.icon];
}
// Resolve only a recorded, allocated choice. Never replace the graph node.
function paintedSprite(n,on,s,d,textures){
 const baseKey=sprite(n,on);
 if(!on||n.ascendancyId!=="Duelist1"||s.asc?.id!=="Duelist1"||!has(s,n.k))return baseKey;
 const id=s.asc.picks[n.k];
 if(!id||!options(d,n).some(([k])=>k===id))return baseKey;
 const a=n.k==="34566"?d.nodes[id]:d.skillOverrides[id];
 if(!a?.icon||String(a.skill)!==id||a.ascendancyId!==n.ascendancyId)return baseKey;
 const key=sprite({display:a},true);
 return textures[key[0]]?.frames[key[1]]?.frame?key:baseKey;
}
// Display-only geometry. Never mutate the graph or use projected edges for BFS.
function projection(a,b,c,groups){
 if(a.ascendancyId!==b.ascendancyId||a.hideConnection||b.hideConnection||
    a.isMastery||b.isMastery)return null;
 const explicit=Number.isFinite(c?.orbitX)&&Number.isFinite(c?.orbitY);
 const center=explicit?{x:c.orbitX,y:c.orbitY}:
  !c&&a.group===b.group&&a.orbit>0&&a.orbit===b.orbit?groups?.[a.group]:null;
 if(!center)return {kind:"line"};
 const {x,y}=center,r=Math.hypot(a.x-x,a.y-y),r2=Math.hypot(b.x-x,b.y-y);
 if(!Number.isFinite(r+r2)||r<=0||Math.abs(r-r2)>.2)return {kind:"line"};
 const start=Math.atan2(a.y-y,a.x-x),end=Math.atan2(b.y-y,b.x-x);
 const delta=Math.atan2(Math.sin(end-start),Math.cos(end-start));
 if(Math.abs(delta)<1e-6||Math.abs(delta)>Math.PI-.001)return {kind:"line"};
 return {kind:explicit?"center":"group",x,y,r:(r+r2)/2,start,delta};
}
function strokeEdge(path,shape,v,x,y,u,t,dx,dy){
 if(shape.kind==="line"){path.moveTo(x+dx,y+dy);path.lineTo(u+dx,t+dy);return}
 const cx=shape.x*v.s+v.x+dx,cy=shape.y*v.s+v.y+dy,r=shape.r*v.s;
 path.moveTo(cx+r*Math.cos(shape.start),cy+r*Math.sin(shape.start));
 path.arc(cx,cy,r,shape.start,shape.start+shape.delta,shape.delta<0);
}
function frameKey(n,on){
 const state=on?"Allocated":"Unallocated";
 if(!n.isMastery&&!n.ascendancyId&&!n.classStartIndex){
  if(n.isBlighted&&n.isNotable)return "frame:BlightedNotableFrame"+state;
  if(n.unlockConstraint?.ascendancy==="Druid1")return "frame:OracleFrame"+(n.isNotable?"Notable":"")+state;
 }
 if(n.ascendancyId==="Duelist1"&&n.isNotable&&n.unlockConstraint?.nodes?.length)return "frame:AscendancyFrameNotable"+state;
 if(n.ascendancyId==="Duelist1"&&[...choices,"34566"].includes(n.k))return "frame:AscendancyFrameMultichoice"+(on?"Allocated":"Unallocated");
 if(n.classStartIndex||n.isMastery||n.unlockConstraint||n.isBlighted||
    n.isMultipleChoiceOption||n.isMultipleChoiceVariant||n.isMultipleChoice)return null;
 if(n.isAscendancyStart)return "frame:AscendancyStartNode";
 const type=n.ascendancyId?(n.isNotable?"AscendancyFrameNotable":"AscendancyFrameNormal"):
  n.isJewelSocket?"JewelFrame":n.isKeystone?"KeystoneFrame":n.isNotable?"NotableFrame":null;
 return "frame:"+(type?type+(on?"Allocated":"Unallocated"):on?"PSSkillFrameActive":"PSSkillFrame");
}
// v5 is a private planner archive. The host still calls PoePlan.read.
const inks=["#51ded5","#ee9cff","#ffb256"];
const choices=["30726","635","57008"],ghosts=["2714","36093","56149","65349"];
const masteryIDs=["32805","46444","18262","49122","13437","18378","8478"];
const exact=(o,names)=>o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).sort().join()===names;
const idOK=k=>typeof k==="string"&&/^(0|[1-9]\d{0,4})$/.test(k)&&+k<=65535;
const slot=(plan=empty())=>({plan:read(plan),asc:null});
function checkSlot(s){
 check(exact(s,"asc,plan")&&s.plan&&s.plan.v!==5,"잘못된 프리셋");
 read(s.plan);const a=s.asc;if(a===null)return;
 check(exact(a,"cap,id,master,nodes,picks,review")&&typeof a.review==="boolean"&&typeof a.id==="string"&&
  [1,2,3].some(i=>a.id===s.plan.job+i)&&Number.isInteger(a.cap)&&a.cap>=0&&a.cap<=8,"전직·한도 오류");
 check(Array.isArray(a.nodes)&&a.nodes.length<=a.cap&&a.nodes.every(idOK)&&new Set(a.nodes).size===a.nodes.length,"전직 ID·비용 오류");
 check(a.picks&&typeof a.picks==="object"&&!Array.isArray(a.picks)&&Object.entries(a.picks).every(([k,v])=>
  a.id==="Duelist1"&&a.nodes.includes(k)&&[...choices,"34566"].includes(k)&&idOK(v)),"선택 효과 오류");
 check(Array.isArray(a.master)&&a.master.length===3&&a.master.every(k=>k===null||
  (a.id==="Duelist1"&&a.nodes.includes("50042")&&masteryIDs.includes(k))),"무기 숙련도 오류");
 const ms=a.master.filter(Boolean);
 check(new Set(ms).size===ms.length,"숙련도 중복 미검증");
 check(!a.nodes.includes("50042")||s.plan.third,"III 상태 불일치");
}
function archive(raw){
 if(raw?.v!==5)return {v:5,rev,legacy:read(raw),slots:[null,null,null]};
 check(exact(raw,"legacy,rev,slots,v")&&raw.rev===rev&&raw.legacy?.v!==5&&
  (raw.legacy===null||raw.legacy?.v===1||raw.legacy?.v===2)&&Array.isArray(raw.slots)&&raw.slots.length===3,"프리셋 보관 형식 오류");
 read(raw.legacy);
 for(const s of raw.slots)if(s!==null)checkSlot(s);
 return structuredClone(raw);
}
function replaceSlot(raw,i,s){
 check(Number.isInteger(i)&&i>=1&&i<=3,"프리셋 번호 오류");
 const out=archive(raw);if(s!==null)checkSlot(s);
 out.slots[i-1]=structuredClone(s);return archive(out);
}
function classesFor(d,g){
 return (d.classes.find(c=>c.name===g.job)?.ascendancies||[]).filter(c=>c.name).map(c=>{
  const roots=[...g.nodes.values()].filter(n=>n.isAscendancyStart&&n.ascendancyId===c.id);
  const ok=roots.length===1&&roots[0].name===c.name&&g.nodes.get(g.start).near.includes(roots[0].k)&&!Object.keys(c.overridePairs||{}).length;
  return {id:c.id,name:c.name,root:ok?roots[0].k:null};
 });
}
function has(s,k){return !!s.asc?.nodes.includes(k)}
function gates(s){
 const third=has(s,"50042"),hunter=has(s,"8272");
 return {third,hunter,mismatch:s.plan.third!==third||(s.plan.v===2&&s.plan.budget.hunter!==hunter)};
}
function makeAsc(d,g,s,id,cap){
 check(s.plan.job===g.job&&classesFor(d,g).some(c=>c.id===id&&c.root),"명칭·시작점 미확인 전직");
 check(!s.asc?.nodes.length||s.asc.id===id,"기존 전직부터 해제하세요");
 const t=structuredClone(s);
 t.asc=t.asc?.id===id?{...t.asc,cap}:{id,cap,nodes:[],picks:{},review:false,master:[null,null,null]};
 checkSlot(t);return t;
}
function options(d,n){
 if(n.ascendancyId!=="Duelist1")return [];
 if(n.k==="34566")return n.in.filter(k=>d.nodes[k]?.multipleChoiceParent===34566).map(k=>[k,d.nodes[k].name,d.nodes[k].stats]);
 if(!choices.includes(n.k))return [];
 return n.variantEffects.map(o=>[String(o.effect),d.skillOverrides[o.effect]?.name||String(o.effect),o.stats]);
}
function reason(n,s){
 const a=s.asc;
 if(!n)return "미등록 노드";
 if(!a||n.ascendancyId!==a.id)return "해당 전직 선택 및 획득 한도 저장 필요";
 if(n.isAscendancyStart)return "전직 시작점 · 0점";
 if(n.isMultipleChoiceOption)return "부모 노드에서 선택 · 별도 배분 불가";
 if(ghosts.includes(n.k))return "전투단을 먼저 선택하세요";
 if(n.unlockConstraint){
  if(n.ascendancyId!=="Duelist1"||!n.near.includes("635")||
    n.unlockConstraint.nodes?.length!==1||String(n.unlockConstraint.nodes[0])!==a.picks["635"])return "선택 효과의 해금 조건 미충족";
 }
 if(n.isFree||n.isMastery||n.hideConnection||n.isBlighted||n.isJewelSocket||n.missing)return "특수 비용·해금 미지원";
 if((n.isMultipleChoiceVariant||n.isMultipleChoice)&&![...choices,"34566"].includes(n.k))return "선택 규칙 미검증";
 return "";
}
function audit(d,g,s){
 checkSlot(s);validate(g,s.plan);
 const a=s.asc;if(!a)return;
 const root=classesFor(d,g).find(c=>c.id===a.id)?.root;
 check(root,"전직 루트 미확인");
 const todo=new Set(a.nodes),q=[root];
 for(const k of a.nodes){
  const n=g.nodes.get(k),why=reason(n,s);
  check(!why,why+" #"+k);
  const opts=options(d,n);
  check(opts.length?opts.some(([x])=>x===a.picks[k]):a.picks[k]===undefined,"선택지 오류 #"+k);
 }
 for(const k of q)for(const j of g.nodes.get(k).near)if(todo.delete(j))q.push(j);
 check(!todo.size,"후속 전직 노드가 연결되지 않습니다");
 for(const k of a.master.filter(Boolean)){
  const n=g.nodes.get(k);
  check(n?.isFree&&n.ascendancyId==="Duelist1"&&n.in.includes("50042"),"숙련도 키 오류");
 }
 if(has(s,"8272")&&s.plan.v===2)check(s.plan.budget.hunter,"전환 상태 불일치");
}
function ascend(d,g,s,k,pick){
 audit(d,g,s);
 const t=structuredClone(s),a=t.asc,n=g.nodes.get(k);
 const why=reason(n,t);check(!why,why);
 const remove=a.nodes.includes(k);
 if(remove){
  if(k==="50042")check(!t.plan.sets[3].length&&!a.master.some(Boolean),"III와 무료 숙련도를 먼저 해제하세요");
  a.nodes.splice(a.nodes.indexOf(k),1);delete a.picks[k];
 }else{
  check(a.nodes.length<a.cap,"획득 전직 포인트 초과");
  check(n.near.some(j=>a.nodes.includes(j)||(g.nodes.get(j).isAscendancyStart&&g.nodes.get(j).ascendancyId===a.id)),"연결된 전직 노드부터 한 칸씩 배분하세요");
  const opts=options(d,n);if(opts.length){
   check(opts.some(([v])=>v===pick),"선택 효과를 지정하세요");a.picks[k]=pick;
  }
  a.nodes.push(k);
 }
 if(n.grantedPassivePoints&&t.plan.v===2)a.review=true;
 if(k==="50042")t.plan.third=!remove;
 if(k==="8272"&&t.plan.v===2)t.plan.budget.hunter=!remove;
 if(remove&&["50042","8272"].includes(k)&&t.plan.v===2)
  check(!points(t.plan).issues.length,"전환 해제 후 한도 초과 · 전용 배분부터 확인하세요");
 audit(d,g,t);return t;
}
function mastery(d,g,s,i,k){
 audit(d,g,s);check(has(s,"50042")&&[1,2,3].includes(i)&&masteryIDs.includes(k),"Manifold Master와 게임 무기 세트 I~III를 확인하세요");
 const t=structuredClone(s),m=t.asc.master;
 check(!m[i-1]||m[i-1]===k,"이 무기 세트의 이전 숙련도를 먼저 해제하세요");
 m[i-1]=m[i-1]?null:k;audit(d,g,t);return t;
}
function editNormal(g,s,i,k){
 const gate=gates(s);
 check(i!==3||gate.third,"게임 III 잠김 · 전직 #50042 필요");
 const p=s.plan,own=p.sets[i]?.includes(k);
 if(!own){
  check(!s.asc?.review,"일반 지급량 변경 · 총점을 재확인하고 예산을 저장하세요");
  check(!gate.mismatch,"이전 수동 전환과 전직 계획 불일치 · 기존 배분을 보존합니다");
  const occupied=p.sets.findIndex(a=>a.includes(k));
  check(occupied<0,"이미 "+labels[occupied]+"에 배분됨 · 자동 공통 전환 및 중복 미지원");
  const ids=p.sets.slice(1).flat();
  check(new Set(ids).size===ids.length,"기존 세트 중복 · 중복 기록을 먼저 검토하세요");
 }
 const result=p.v===2?change(g,p,i,k):route(g,p,i,k);
 const t=structuredClone(s);t.plan=result.next;
 return {...result,next:t,delta:points(t.plan).used-points(p).used};
}
function visible(n,s){
 if(n.ascendancyId!=="Duelist1")return true;
 const choice=s.asc?.id==="Duelist1"?s.asc.picks["635"]:null;
 if(ghosts.includes(n.k))return !choice;
 if(n.unlockConstraint)return !!choice&&String(n.unlockConstraint.nodes[0])===choice;
 return true;
}
const paintings=Object.freeze({
 "Druid": "background-druid",
 "Duelist": "background-duelist",
 "Huntress": "background-huntress",
 "Mercenary": "background-mercenary",
 "Monk": "background-monk",
 "Ranger": "background-ranger",
 "Shadow": "background-shadow",
 "Sorceress": "background-sorceress",
 "Warrior": "background-warrior",
 "Witch": "background-witch"
});
// Pinned ClassN slots with a named image and an existing verified start.
// Keep holes in the original array (e.g. Pathfinder = Ranger3).
const portraitSlots=Object.freeze({
 Witch1:1,
 Witch2:2,
 Ranger1:1,
 Ranger3:3,
 Duelist1:1,
 Duelist2:2,
 Shadow1:1,
 Shadow2:2,
 Warrior1:1,
 Warrior3:3,
 Sorceress1:1,
 Sorceress2:2,
 Sorceress3:3,
 Huntress1:1,
 Huntress2:2,
 Huntress3:3,
 Mercenary1:1,
 Mercenary2:2,
 Monk1:1,
 Monk3:3,
 Druid1:1,
 Druid2:2
});
function terrainKey(s){
 const j=s.plan.job;
 if(!Object.hasOwn(paintings,j))return null;
 const id=s.asc?.id;
 const i=id&&Object.hasOwn(portraitSlots,id)&&id===j+portraitSlots[id]?portraitSlots[id]:0;
 return "class"+j+":Class"+i;
}
function mount(host,record,write){
 const box=host.attachShadow({mode:"open"});
 box.innerHTML=`<style>
 :host{display:block;margin:0 0 20px;color:#ede4d3;font:14px/1.6 system-ui}
 section{background:#12171e;padding:14px;border:1px solid #41444b;border-radius:12px}
 header{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:6px 0}
 button,select,input{background:#232c36;color:inherit;border:1px solid #59626a;padding:7px;border-radius:5px}
 button{cursor:pointer}button:disabled{opacity:.5}small{color:#a9b6c6}
 article{position:relative}canvas{display:block;background:#0a0e15;width:100%;height:clamp(360px,65vh,900px);touch-action:none;cursor:grab}
 pre{position:absolute;pointer-events:none;max-width:min(360px,85%);background:#0b0c10f5;border:1px solid #c5a16b;color:#f2d398;padding:10px;margin:0;white-space:pre-wrap;font:13px/1.55 system-ui;overflow-wrap:anywhere}
 output{display:block;color:#ffdf9b;overflow-wrap:anywhere}b{font-weight:500}
 </style><section>
 <header>GGG 1.0.1 · 연결 계획 실험판 <button id="load">전체 트리 불러오기</button>
 <span id="status" role="status"></span></header>
 <div id="work" hidden><style>
 #slots button[aria-pressed=true]{border-color:var(--ink);color:var(--ink);box-shadow:inset 0 -2px var(--ink)}
 #slots button{min-width:92px} #linked{color:var(--ink);font-weight:600}
 #usage,#ascInfo{padding:4px 0}#warning{color:#ffd38a}#pick{max-width:95%}
 </style>
 <header id="slots"><strong>앱 계획</strong>
 <button id="s1">1 · 청록</button><button id="s2">2 · 보라</button><button id="s3">3 · 주황</button>
 <label><input type="checkbox" id="compare">같은 직업 계획 비교</label>
 <button id="old">이전 배분 보기</button><button id="copy">이전 배분을 빈 계획에 복사</button>
 </header><div id="linked"></div>
 <small>장비 선택은 앱 계획만 바꿉니다. 바깥 고리는 계획 색, 안쪽 선은 공통 금색 · 게임 I 빨강 · II 초록 · III 파랑입니다. 비교 고리는 비용과 연결에 포함되지 않습니다.</small>
 <header><select id="job" aria-label="계획 직업"></select>
 <label>게임 배분 <select id="mode"></select></label>
 <button id="fit">전체</button><button id="home">직업 시작</button><button id="jump">전직 확대</button>
 <input id="query" placeholder="ID 또는 영문 이름" size="16"><button id="find">찾기</button></header>
 <header id="advanced"><label>전직 <select id="asc"></select></label>
 <label>획득 전직점 <input id="cap" type="number" min="0" max="8" step="1" style="width:4em"></label>
 <button id="saveAsc">전직 설정</button><button id="cancelAsc">입력 취소</button></header>
 <div id="ascInfo"></div>
 <small>전직 노드는 별도 점수로 한 칸씩 선택합니다. 무기 숙련도는 게임 세트를 지정하세요. 전직으로 지급되는 일반 포인트는 총점에 한 번만 포함하세요.</small>
 <header id="budget"><label>확인한 일반 총점 <input id="total" type="number" min="0" style="width:6em"></label>
 <label>캠페인 획득 <input id="campaign" type="number" min="0" max="24" style="width:5em"> / 24</label>
 <label><input type="checkbox" id="boon">올로스 보상 직접 확인</label>
 <button id="saveBudget">예산 저장</button><button id="undoBudget">입력 취소</button></header>
 <div id="usage"></div><div id="warning" role="status"></div>
 <article><canvas></canvas><pre hidden></pre></article>
 <header><select id="pick" aria-label="전직 선택 효과" hidden></select><button id="apply" disabled>선택 적용</button>
 <button id="cancel">선택 취소</button><small id="art"></small></header>
 <output aria-live="polite"></output><small>휠 확대 · 드래그 이동 · 클릭 후 적용. 회색은 표시용 연결선입니다. 수동 기록은 별도로 보존합니다.</small>
 </div><small>This product isn't affiliated with or endorsed by Grinding Gear Games in any way.</small>
 </section>`;
 const $=id=>box.getElementById(id),canvas=box.querySelector("canvas"),tip=box.querySelector("pre"),
 ctx=canvas.getContext("2d"),msg=box.querySelector("output");
 let preset=1,legacy=false,s,book,modes=[0,0,0],loadedSlot=0,drafting="",roots=[];
 let d,g,p,owner,plan,mode=0,pending,drag,v={s:1,x:0,y:0},scheduled=false,valid=false;
 const textures={};
 let backdrop=null,wanted="",generation=0,artStatus="",portraitStatus="";
 function report(){ $("art").textContent=[artStatus,portraitStatus].filter(Boolean).join(" · ") }
 async function portrait(){
  const key=terrainKey(s),name=key?paintings[s.plan.job]:"";
  if(name===wanted&&name){
   if(backdrop){portraitStatus=backdrop.frames[key]?"":"직업 그림 없음";report()}
   return;
  }
  wanted=name;
  const token=++generation;
  backdrop?.image.close?.();backdrop=null;
  portraitStatus=name?"직업 그림 로딩 중":"직업 그림 미확인 · 기본 배경";report();
  if(!name)return;
  try{
   const sheet=await atlas(name);
   if(token!==generation||!canvas.isConnected){sheet.image.close?.();return}
   backdrop=sheet;portraitStatus=sheet.frames[terrainKey(s)]?"":"직업 그림 없음";
   request();
  }catch(e){
   if(token!==generation)return;
   wanted="";portraitStatus="직업 그림 로드 실패 · 기본 배경";
  }
  report();
 }
 let visibleEdges=[],shown=[],rings=[];
 $("compare").onchange=()=>request();
 for(const j of jobs)$("job").add(new Option(j,j));
 function clear(t=""){
  pending=null;$("pick").hidden=true;$("apply").disabled=true;msg.textContent=t;tip.hidden=true;request();
 }
 function request(){if(!scheduled){scheduled=true;requestAnimationFrame(()=>{scheduled=false;if(g&&canvas.clientWidth)draw()})}}
 function focus(n){
  const w=canvas.clientWidth,h=canvas.clientHeight;
  if(!w||!h)return;
  const s=n? .32 : .94*Math.min(w/(d.max_x-d.min_x),h/(d.max_y-d.min_y));
  v={s,x:w/2-s*(n?.x??(d.max_x+d.min_x)/2),y:h/2-s*(n?.y??(d.max_y+d.min_y)/2)};
  tip.hidden=true;request();
 }

 function list(el,rows,value){
  el.replaceChildren();for(const [k,name,locked] of rows){const opt=new Option(name,String(k));opt.disabled=!!locked;el.add(opt)}
  el.value=String(value);
 }
 function describe(n){
  if(legacy)return "이전 기록 · 읽기 전용";
  if(n.ascendancyId){
   if(masteryIDs.includes(n.k))return has(s,"50042")&&mode>0?"무료 숙련도 · 세트당 1개":"#50042 및 게임 세트 선택 필요";
   return reason(n,s)||(has(s,n.k)?"전직 해제 후보":"전직 1점 · 인접 배분");
  }
  if(n.classStartIndex)return "직업 시작점 · 무료";
  if(n.isMastery)return "마스터리 배경 · 배분 불가";
  if(n.unlockConstraint||n.isFree||n.isBlighted||n.hideConnection)return "특수 조건·비용 미확인 · 배분 차단";
  if(mode&&(n.isKeystone||n.isJewelSocket))return "공통에서만 배분";
  const j=p.sets.findIndex(arr=>arr.includes(n.k));
  return j>=0&&j!==mode?labels[j]+"에 이미 배분 · 중복 차단":allowed(n,mode)?"일반 1점 · 경로 확인 필요":"선택 조건 미검증 · 열람 전용";
 }
 function headers(){
  const gate=gates(s),a=s.asc;
  mode=legacy?0:modes[preset-1];
  if(mode===3&&!gate.third)mode=modes[preset-1]=0;
  boxElement().style.setProperty("--ink",legacy?"#cbd2dd":inks[preset-1]);
  for(let i=1;i<=3;i++)$("s"+i).setAttribute("aria-pressed",String(!legacy&&preset===i));
  $("linked").textContent=legacy?"이전 단일 배분 · 읽기 전용":"앱 프리셋 "+preset+" · "+p.job+" · 게임 "+labels[mode]+" · 다른 프리셋과 독립";
  $("old").hidden=!book.legacy;$("old").textContent=legacy?"계획으로 돌아가기":"이전 배분 보기";
  $("copy").disabled=legacy||!book.legacy||!!book.slots[preset-1];
  $("job").value=p.job;$("job").disabled=legacy||!!s.asc||!!p.budget||p.sets.some(arr=>arr.length);
  list($("mode"),labels.map((l,i)=>[i,i===3&&!gate.third?"III 잠김 · #50042 필요":l,i===3&&!gate.third]),mode);
  $("mode").disabled=legacy;
  roots=classesFor(d,g);
  list($("asc"),[["","전직 선택"],...roots.map(c=>[c.id,c.name+(c.root?"":" · 미확인"),!c.root])],a?.id||"");
  $("asc").disabled=legacy||!!a?.nodes.length;
  $("cap").value=a?.cap??"";
  $("total").value=p.budget?.total??"";$("campaign").value=p.budget?.campaign??"";
  $("boon").checked=!!p.budget?.boon;
  for(const k of ["cap","total","campaign","boon","saveBudget","saveAsc"])$(k).disabled=legacy;
  const extra=(a?.nodes||[]).reduce((n,k)=>n+(g.nodes.get(k)?.grantedPassivePoints||0),0);
  $("ascInfo").textContent=a?"전직 "+a.nodes.length+"/"+a.cap+" · 일반 지급 +"+extra+" (자동 가산 없음) · 무료 숙련도 "+
   a.master.map((k,i)=>labels[i+1]+" "+(k?g.nodes.get(k)?.name:"—")).join(" / "):"전직 미설정 · 실제 획득량을 입력하세요.";
  $("usage").textContent=summary(p);
  $("warning").textContent=[p.v===1?"예산 미확인 초안 · 실제 사용 가능 여부 미판정":"입력 예산 기준 · 게임 내 유효성 미인증",
   gate.mismatch?"이전 전환 기록 보존 중 · 전직 증빙 전 추가 차단":"",
   a?.review?"지급량 변경 · 일반 총점을 재확인하세요":"",
   "동일 노드 세트 중복과 미지원 특수 경로는 차단합니다."].filter(Boolean).join(" / ");
 }
 function boxElement(){return host}
 function sync(force=false){
  const r=record();if(!d||!canvas.isConnected)return;
  if(!force&&r===owner&&plan===r.tree&&loadedSlot===preset&&g){request();return}
  if(owner!==r){modes=[0,0,0];legacy=false}
  const lost=drafting;drafting="";owner=r;plan=r.tree;loadedSlot=preset;drag=null;valid=false;g=null;
  clear(lost?"저장하지 않은 설정 입력이 취소되었습니다.":"");$("work").hidden=false;
  try{
   book=archive(plan);
   s=legacy?slot(book.legacy):book.slots[preset-1]||slot();
   p=s.plan;g=graph(d,p.job);
   rings=book.slots.map(t=>new Set(t?.plan.job===p.job?[...t.plan.sets.flat(),...t.asc?.nodes||[],...t.asc?.master||[]]:[]));
   $("compare").disabled=legacy;
   for(let i=1;i<=3;i++)$("s"+i).style.color=inks[i-1];
   shown=[...g.nodes.values()].filter(n=>visible(n,s));
   visibleEdges=g.edges.filter(([a,b])=>visible(a,s)&&visible(b,s)).map(([a,b,c])=>[a,b,projection(a,b,c,d.groups)]).filter(e=>e[2]);
   headers();audit(d,g,s);valid=true;void portrait();
   $("status").textContent="1a72b08 · 계획용 · 앱 프리셋 3개";
  }catch(e){$("status").textContent="편집 중지 · "+e.message;clear(e.message)}
  request();
 }
 function selectPreset(i){
  if(!Number.isInteger(i)||i<1||i>3)return false;
  preset=i;legacy=false;clear();drag=null;sync(true);return true;
 }
 function commit(t){
  check(!legacy&&valid&&owner===record()&&owner.tree===plan&&loadedSlot===preset,"기록 변경 또는 잠금 · 다시 확인하세요");
  audit(d,graph(d,t.plan.job),t);
  write(replaceSlot(plan,preset,t));sync(true);
 }
 function run(fn){try{fn()}catch(e){clear(e.message)}}
 for(let i=1;i<=3;i++)$("s"+i).onclick=()=>selectPreset(i);
 $("old").onclick=()=>{if(book?.legacy){legacy=!legacy;sync(true)}};
 $("copy").onclick=()=>run(()=>{
  check(!book.slots[preset-1]&&book.legacy,"빈 계획에서만 복사 가능");
  commit(slot(book.legacy));
 });
 $("job").onchange=()=>run(()=>{check(!$("job").disabled,"기존 계획 직업 잠김");commit(slot(empty($("job").value)))});
 $("mode").onchange=()=>{const i=Number($("mode").value);
  if(!valid||legacy||!Number.isInteger(i)||i<0||i>(gates(s).third?3:2)){$("mode").value=String(mode);return;}
  modes[preset-1]=i;mode=i;clear();drag=null;
  $("linked").textContent="앱 프리셋 "+preset+" · "+p.job+" · 게임 "+labels[mode]+" · 다른 프리셋과 독립";
 };
 function draft(k){
  if(drafting&&drafting!==k){sync(true);clear("두 설정을 동시에 변경할 수 없습니다. 한 항목씩 저장하세요.");return}
  drafting=k;clear("설정을 저장하거나 입력을 취소하세요.");$("job").disabled=true;$("copy").disabled=true;
 }
 $("advanced").oninput=()=>draft("asc");$("budget").oninput=()=>draft("budget");
 $("cancelAsc").onclick=$("undoBudget").onclick=()=>sync(true);
 $("saveBudget").onclick=()=>run(()=>{
  check(drafting!=="asc","전직 설정부터 완료하세요");
  const gate=gates(s);check(!gate.mismatch,"종전 전환과 전직 선택을 먼저 일치시키세요");
  const t=structuredClone(s);
  t.plan=withBudget(p,$("total").valueAsNumber,$("campaign").valueAsNumber,gate.third,gate.hunter,$("boon").checked);
  if(t.asc)t.asc.review=false;
  drafting="";commit(t);
 });
 function jump(){
  const id=roots.find(c=>c.id===(s.asc?.id||$("asc").value))?.id;
  const nodes=shown.filter(n=>id&&n.ascendancyId===id);
  if(!nodes.length)return clear("먼저 전직을 선택하세요");
  const xx=nodes.map(n=>n.x),yy=nodes.map(n=>n.y),x=Math.min(...xx),y=Math.min(...yy),w=Math.max(...xx)-x,h=Math.max(...yy)-y;
  const scale=Math.min(1,canvas.clientWidth/(w+340),canvas.clientHeight/(h+340));
  if(scale>0)v={s:scale,x:canvas.clientWidth/2-(x+w/2)*scale,y:canvas.clientHeight/2-(y+h/2)*scale};
  clear();
 }
 $("saveAsc").onclick=()=>run(()=>{
  check(drafting!=="budget","예산 입력부터 완료하세요");
  const next=makeAsc(d,g,s,$("asc").value,$("cap").valueAsNumber);
  drafting="";commit(next);jump();
 });
 $("jump").onclick=jump;
 $("fit").onclick=()=>focus();$("home").onclick=()=>focus(g.nodes.get(g.start));
 $("find").onclick=()=>{
  const q=$("query").value.trim().toLowerCase();
  const n=shown.find(a=>a.k===q)||shown.find(a=>q&&a.display.name?.toLowerCase().includes(q));
  if(n){focus(n);clear(n.k+" "+n.display.name+" · "+describe(n))}else clear("없거나 잠긴 선택 효과");
 };
 $("cancel").onclick=()=>clear();
 $("apply").onclick=()=>run(()=>{if(valid&&pending&&!drafting)commit(pending.next)});
 $("load").onclick=async()=>{
  $("load").disabled=true;$("status").textContent="고정 버전 확인 중…";
  try{
   d=await load();sync();focus();
   $("load").hidden=true;
   const failures=[];
   await Promise.all(["skills","skills-disabled","mastery-effect-disabled","frame","background"].map(async name=>{
    try{textures[name]=await atlas(name);request()}catch(e){failures.push(name+" "+e.message)}
   }));
   artStatus=failures.length?"기호로 대체 · "+failures.join(" / "):"공통 아틀라스 5종 로드 · 미매칭은 기호";report();
  }catch(e){$("load").disabled=false;$("status").textContent="불러오기 실패 · "+e.message}
 };
 function draw(){
  const w=canvas.clientWidth,h=canvas.clientHeight,r=Math.min(2,devicePixelRatio||1);
  if(canvas.width!==Math.round(w*r)||canvas.height!==Math.round(h*r)){
   canvas.width=Math.round(w*r);canvas.height=Math.round(h*r);
  }
  ctx.setTransform(r,0,0,r,0,0);ctx.clearRect(0,0,w,h);
  const X=a=>a.x*v.s+v.x,Y=a=>a.y*v.s+v.y;
  if(textures.background){
   const tile=ctx.createPattern(textures.background.image,"repeat");
   if(tile){ctx.fillStyle=tile;ctx.fillRect(0,0,w,h)}
  }
  const frames=valid&&wanted===paintings[p.job]?backdrop?.frames:null;
  const pic=frames?.[terrainKey(s)]?.frame??frames?.["class"+p.job+":Class0"]?.frame;
  if(pic&&v.x+1500*v.s>0&&v.x-1500*v.s<w&&v.y+1500*v.s>0&&v.y-1500*v.s<h){
   ctx.save();ctx.globalAlpha=.82;
   ctx.drawImage(backdrop.image,pic.x,pic.y,pic.w,pic.h,v.x-1500*v.s,v.y-1500*v.s,3000*v.s,3000*v.s);ctx.restore();
  }
  const sets=p.sets.map(a=>new Set(a)),preview=new Set(pending?.path);
  function mask(a){
   if(!valid)return 0;
   if(a.ascendancyId){
    const i=s.asc?.master.indexOf(a.k)??-1;
    if(i>=0)return 1<<(i+1);
    return has(s,a.k)||(s.asc?.id===a.ascendancyId&&a.isAscendancyStart)?1:0;
   }
   if(a.k===g.start||sets[0].has(a.k))return 1;
   return (sets[1].has(a.k)?2:0)|(sets[2].has(a.k)?4:0)|(sets[3].has(a.k)?8:0);
  }
  const paths=Array.from({length:5},()=>new Path2D());
  for(const [a,b,shape] of visibleEdges){
   const x=X(a),y=Y(a),u=X(b),t=Y(b);
   // A curved segment can cross the viewport even when both endpoints are outside.
   if(shape.kind==="line"){
    if(Math.max(x,u)<-6||Math.min(x,u)>w+6||Math.max(y,t)<-6||Math.min(y,t)>h+6)continue;
   }else{
    const cx=X(shape),cy=Y(shape),r=shape.r*v.s+6;
    if(cx+r<0||cx-r>w||cy+r<0||cy-r>h)continue;
   }
   const A=mask(a),B=mask(b),m=a.hideConnection||b.hideConnection?0:A===1?B:B===1?A:A&B;
   const list=m?[1,2,4,8].filter(k=>m&k).map(k=>1+Math.log2(k)):[0];
   list.forEach((j,i)=>{
    const o=(i-(list.length-1)/2)*3/(Math.hypot(u-x,t-y)||1),dx=(t-y)*o,dy=(x-u)*o;
    strokeEdge(paths[j],shape,v,x,y,u,t,dx,dy);
   });
  }
  paths.forEach((path,i)=>{ctx.lineWidth=i?2.6:1;ctx.strokeStyle=i?colors[i-1]:"#354252";ctx.stroke(path)});
  const showAll=$("compare").checked;
  for(const a of shown){
   const x=X(a),y=Y(a),z=radius(a),m=mask(a);
   if(x< -z||x>w+z||y< -z||y>h+z)continue;
   ctx.beginPath();ctx.arc(x,y,z,0,2*Math.PI);ctx.fillStyle=a.isMastery?"#473751":"#1e2834";ctx.fill();
   const fk=frameKey(a,!!m),rim=z>=6&&fk&&textures.frame?.frames[fk]?.frame;
   if(z>=6){
    const [name,key]=paintedSprite(a,!!m,s,d,textures),sheet=textures[name],f=sheet?.frames[key]?.frame;
    if(a.classStartIndex){
     ctx.fillStyle=m?colors[0]:"#aaa";ctx.textAlign="center";ctx.fillText("+",x,y+4);
    }else if(f){
     const scale=2*z/(rim?Math.max(rim.w,rim.h):Math.max(f.w,f.h));
     ctx.drawImage(sheet.image,f.x,f.y,f.w,f.h,x-f.w*scale/2,y-f.h*scale/2,f.w*scale,f.h*scale);
    }
    else {ctx.fillStyle="#eee";ctx.textAlign="center";ctx.fillText(a.classStartIndex?"S":a.isMastery?"M":"·",x,y+4)}
   }
   if(rim){
    const scale=2*z/Math.max(rim.w,rim.h);
    ctx.drawImage(textures.frame.image,rim.x,rim.y,rim.w,rim.h,x-rim.w*scale/2,y-rim.h*scale/2,rim.w*scale,rim.h*scale);
    if(!m&&!preview.has(a.k)&&!showAll)continue;
   }
   if(!legacy){
    const compare=showAll;
    for(let i=0;i<3;i++){
     if(i===preset-1?!m:!compare||!rings[i].has(a.k))continue;
     ctx.beginPath();ctx.arc(x,y,z+Math.min(4,z*.3)+(compare?i*2:0),0,2*Math.PI);
     ctx.strokeStyle=inks[i];ctx.lineWidth=i===preset-1?2:1;ctx.stroke();
    }
   }
   const bands=m?[0,1,2,3].filter(i=>m&(1<<i)):[-1];
   bands.forEach((j,i)=>{
    ctx.beginPath();ctx.arc(x,y,z,Math.PI*2*i/bands.length,Math.PI*2*(i+1)/bands.length);
    ctx.strokeStyle=preview.has(a.k)?"white":colors[j]||"#8794a6";ctx.lineWidth=preview.has(a.k)?4:m?2.5:1;ctx.stroke();
   });
  }
 }
 function radius(a){return Math.max(1.6,Math.min(46,v.s*(a.classStartIndex||a.isKeystone?62:a.isNotable||a.isMastery?43:28)))}
 function hit(x,y){
  let best,dist=Infinity;
  for(const a of shown){
   const dx=x-v.x-v.s*a.x,dy=y-v.y-v.s*a.y,t=dx*dx+dy*dy;
   if(t<dist&&t<=(radius(a)+3)**2){best=a;dist=t}
  }
  return best;
 }
 function point(e){const b=canvas.getBoundingClientRect();return [e.clientX-b.left,e.clientY-b.top]}
 canvas.onwheel=e=>{
  e.preventDefault();if(drag||!e.deltaY)return;
  v=zoom(v,...point(e),Math.exp(-Math.sign(e.deltaY)*.2));tip.hidden=true;request();
 };
 canvas.onpointerdown=e=>{
  if(e.button!==0||drag||!g)return;
  canvas.setPointerCapture(e.pointerId);drag={id:e.pointerId,x:e.clientX,y:e.clientY,v,moved:false};tip.hidden=true;
 };
 function move(e){
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(Math.hypot(dx,dy)>4)drag.moved=true;
  if(drag.moved){v=pan(drag.v,dx,dy);request()}
 }
 canvas.onpointermove=e=>{
  if(!g)return;
  if(drag){if(drag.id===e.pointerId)move(e);return}
  const [x,y]=point(e),a=hit(x,y);tip.hidden=!a;if(!a)return;
  tip.textContent=[a.display.name||"—","#"+a.k+(a.display!==a?" → "+a.display.skill:""),
   a.ascendancyId,a.missing?"대체 정보 누락":null,...a.display.stats,
   ...options(d,a).filter(([k])=>k===s.asc?.picks[a.k]).flatMap(([,name,stats])=>[name,...stats]),
   $("compare").checked&&!legacy?"프리셋 기록 "+(rings.map((r,i)=>r.has(a.k)?i+1:null).filter(Boolean).join("·")||"없음"):"",
   describe(a)].filter(Boolean).join("\n");
  tip.style.left=Math.max(0,Math.min(canvas.clientWidth-tip.offsetWidth,x+15))+"px";
  tip.style.top=Math.max(0,Math.min(canvas.clientHeight-tip.offsetHeight,y+15))+"px";
 };
 canvas.onpointerleave=()=>tip.hidden=true;
 canvas.onpointercancel=canvas.onlostpointercapture=e=>{if(drag?.id===e.pointerId)drag=null};
 canvas.onpointerup=e=>{
  if(!drag||drag.id!==e.pointerId)return;
  move(e);const moved=drag.moved;drag=null;if(moved||!valid)return;
  const a=hit(...point(e));clear();if(!a)return;
  try{
   check(!drafting,"먼저 예산을 저장하거나 입력을 취소하세요.");
   check(!legacy,"이전 기록은 읽기 전용입니다. 빈 계획에 복사해 편집하세요.");
   const k=a.k;
   if(a.ascendancyId){
    if(masteryIDs.includes(k)){
     const next=mastery(d,g,s,mode,k);
     pending={next,path:[k]};msg.textContent=labels[mode]+" · "+a.name+" · 무료 "+(next.asc.master[mode-1]?"선택":"해제");
    }else{
     const remove=has(s,k),opts=options(d,a);
     const why=reason(a,s);check(!why,why);
     const prepare=pick=>{
      const next=ascend(d,g,s,k,pick);
      pending={next,path:[k]};
      msg.textContent=a.name+" · 전직 "+(remove?"−1":"+1")+" · "+next.asc.nodes.length+"/"+next.asc.cap+
       (pick?" · "+opts.find(([id])=>id===pick)[2].join(" "):"")+
       (k==="50042"?" · 무기 III 및 6점 전환":k==="8272"?" · 100점 전환":"");
      $("apply").disabled=false;request();
     };
     if(opts.length&&!remove){
      list($("pick"),[["","효과를 직접 선택",true],...opts.map(([id,name])=>[id,name])],"");
      $("pick").hidden=false;msg.textContent=a.name+" · 효과를 선택하세요.";
      $("pick").onchange=()=>run(()=>{if(!$("pick").hidden)prepare($("pick").value)});
      return;
     }
     prepare();return;
    }
   }else{
    pending=editNormal(g,s,mode,k);
    msg.textContent=labels[mode]+" · 공유 사용량 변화 "+(pending.delta>0?"+":"")+pending.delta+" · "+
     pending.path.map(j=>g.nodes.get(j).display.name+" #"+j).join(" → ")+(p.v===1?" · 미검증 초안":"");
   }
   $("apply").disabled=false;request();
  }catch(err){clear(err.message)}
 };
 new ResizeObserver(()=>{if(g&&canvas.clientWidth){if(v.s===1&&v.x===0&&v.y===0)focus();else request()}}).observe(canvas);
 sync.selectPreset=selectPreset;
 return sync;
}
globalThis.PoePlan={projection,strokeEdge,frameKey,read:raw=>raw?.v===5?archive(raw):read(raw),
 empty,graph,validate,change,withBudget,points,summary,zoom,pan,mount,load,sprite,
 archive,replaceSlot,slot,classesFor,makeAsc,ascend,mastery,audit,visible,editNormal,gates,terrainKey,options,inks};
})();
