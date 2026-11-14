#!/usr/bin/env python3
"""Builds the single update-screen page (usr/share/lmg/update-ui/index.html) from the team's scene files.

The drawing code of every scene is taken unchanged from assets/update-scenes/error/12-restored.html (it contains all six
scenes: files, circle, gears, LMG logo, error mark, clock). Only two things are replaced:
  * the fixed timeline (which looped every ~10 s) -> a driver that follows the REAL update progress, reading
    status.json from the local update server, and plays the team's own transition segments between scenes;
  * the Google Fonts link -> the font file shipped next to the page (the update screen has no internet).
Usage: python3 tools/build_update_ui.py
"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets/update-scenes/error/12-restored.html")
OUT = os.path.join(ROOT, "config/includes.chroot_after_packages/usr/share/lmg/update-ui/index.html")

DRIVER = r'''/* ---------- LMG update driver: the scene follows the real work (status.json), the transitions are the team's own ---------- */
const COL=1.3,sceneList=[S1,S2,S3,S4,S5,S6],apex=hexO[0];
const capEl=document.getElementById('cap'),subEl=document.getElementById('sub');
const CAP={a:"Updating your OS",b:"Checking that the update installed correctly",c:"Optimizing the operating system",d:"Finishing up",
  e:"Update unsuccessful\nRolling back to backup",f:"Restored to the previous version\nEverything is back as it was"};
function render(sc,t,c,rev,time,tint){
  ctx.setTransform(1,0,0,1,0,0);ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over';
  ctx.fillStyle='#000';ctx.fillRect(0,0,cv.width,cv.height);
  ctx.setTransform(dpr*S,0,0,dpr*S,dpr*W/2,dpr*H/2);
  const ag=ctx.createRadialGradient(0,0,0,0,0,420);ag.addColorStop(0,'rgba(20,70,220,.10)');ag.addColorStop(1,'rgba(10,30,150,0)');
  ctx.fillStyle=ag;ctx.beginPath();ctx.arc(0,0,420,0,TAU);ctx.fill();
  const tc=Math.max(t,0);
  let strokes=sc.strokes(tc,c);
  if(c>0&&strokes.length)strokes=morph(strokes,c,rev);
  for(const s of strokes)drawStroke(s);
  const k=1-clamp(c*3);
  if(k>0)sc.overlay(tc,k,c);
  let dx=0,dy=0,da=clamp((c-.7)/.3);
  if(sc===S4&&t>=0&&t<.6){da=1;const e=eio(t/.6);dx=apex[0]*e;dy=apex[1]*e}
  mainDot(dx,dy,da,time);
  if(tint>0){ctx.setTransform(1,0,0,1,0,0);ctx.globalCompositeOperation='hue';ctx.globalAlpha=tint;ctx.fillStyle='#ff1a1a';ctx.fillRect(0,0,cv.width,cv.height);ctx.globalCompositeOperation='source-over';ctx.globalAlpha=1}
}
const NUM={files:1,circle:2,gears:3,lmg:4,error:5,restored:6};
const CAPK={files:'a',circle:'b',gears:'c',lmg:'d',error:'e',restored:'f'};
const T0={files:3,circle:1.5,gears:1.4,lmg:6,error:3,restored:3};   /* time of each scene once its "form" part is over */
const TINT={error:1};
/* the team's transition segments (hold -> collapse -> form), t = the current time of the scene we leave */
const EDGE={
 'files>circle':t=>[{sc:1,mode:'hold',t0:t,dur:.6,cap:'a'},{sc:1,mode:'collapse',t0:t+.6,dur:1.3,cap:'a'},{sc:2,mode:'form',dur:1.5,cap:'b'}],
 'circle>gears':t=>[{sc:2,mode:'hold',t0:t,dur:.6,cap:'b'},{sc:2,mode:'collapse',t0:t+.6,dur:1.3,cap:'b'},{sc:3,mode:'form',dur:1.4,cap:'c'}],
 'gears>lmg':t=>[{sc:3,mode:'hold',t0:t,dur:.6,cap:'c'},{sc:3,mode:'collapse',t0:t+.6,dur:1.3,cap:'c'},{sc:4,mode:'form',dur:6.0,cap:'d',delay:3.5}],
 'circle>error':t=>[{sc:2,mode:'hold',t0:t,dur:.6,cap:'b'},{sc:2,mode:'collapse',t0:t+.6,dur:1.3,cap:'b',tint:'ramp'},{sc:5,mode:'form',dur:3.0,cap:'e',tint:1,delay:.4,fade:1.2}],
 'error>restored':t=>[{sc:5,mode:'hold',t0:t,dur:.6,cap:'e',tint:1},{sc:5,mode:'collapse',t0:t+.6,dur:1.3,cap:'e',tint:1},{sc:6,mode:'form',dur:3.0,cap:'f',tint:'down',delay:.5,fade:1.2}],
 'restored>lmg':t=>[{sc:6,mode:'hold',t0:t,dur:.6,cap:'f'},{sc:6,mode:'collapse',t0:t+.6,dur:1.3,cap:'f'},{sc:4,mode:'form',dur:6.0,cap:'d',delay:3.5}]
};
const GRAPH={files:['circle'],circle:['gears','error'],gears:['lmg'],error:['restored'],restored:['lmg'],lmg:[]};
function findPath(a,b){
  const q=[[a]],seen={[a]:1};
  while(q.length){const p=q.shift(),n=p[p.length-1];if(n===b)return p;for(const m of GRAPH[n]||[])if(!seen[m]){seen[m]=1;q.push(p.concat([m]))}}
  return null;
}
const holdSeg=(n,dur,t0)=>({sc:NUM[n],mode:'hold',t0:t0==null?T0[n]:t0,dur:dur,cap:CAPK[n],tint:TINT[n]||0});
let clock=0,last=performance.now(),segs=[],idx=-1,segStart=0,cur=null,target=null,want=null,override=null,shown=false;
function startScene(n){segs=[holdSeg(n,Infinity)];idx=0;segStart=clock;cur=n;target=n}
function plan(to){
  const p=findPath(cur,to);
  if(!p){startScene(to);return}
  let t=segs[idx].t0+(clock-segStart),out=[];
  for(let i=1;i<p.length;i++){
    out=out.concat(EDGE[p[i-1]+'>'+p[i]](t));t=T0[p[i]];
    if(i<p.length-1){out.push(holdSeg(p[i],1.2));t+=1.2}
  }
  out.push(holdSeg(p[p.length-1],Infinity));
  segs=out;idx=0;segStart=clock;target=p[p.length-1];
}
function tick(now){
  const dt=Math.min(.1,(now-last)/1000);last=now;clock+=dt;
  if(want&&cur===null)startScene(want);
  if(cur===null){requestAnimationFrame(tick);return}
  let el=clock-segStart;
  while(idx<segs.length-1&&el>=segs[idx].dur){el-=segs[idx].dur;segStart+=segs[idx].dur;idx++}
  const atHold=idx===segs.length-1;
  if(atHold&&cur!==target)cur=target;
  if(atHold&&want&&want!==cur&&target===cur)plan(want);
  const seg=segs[idx];el=clock-segStart;
  const sc=sceneList[seg.sc-1];let t,c=0,rev=false,op=1;
  if(seg.mode==='hold'){t=seg.t0+el}
  else if(seg.mode==='collapse'){t=seg.t0+el;c=clamp(el/COL);op=1-sstep(el/COL)}
  else{t=el;c=sc.u>0?clamp(1-el/sc.u):0;rev=true;op=sstep((el-(seg.delay||0))/(seg.fade||1.2))}
  const tint=seg.tint==='ramp'?sstep(el/COL):seg.tint==='down'?1-sstep(el/1.4):(seg.tint||0);
  render(sc,t,c,rev,clock,tint);
  const txt=(atHold&&override)?override:(CAP[seg.cap]||'');
  if(txt!==capEl.__t){capEl.textContent=txt;capEl.__t=txt;capEl.className=seg.cap==='e'?'red':''}
  capEl.style.opacity=op;
  subEl.style.top=((parseFloat(capEl.style.top)||0)-34)+'px';
  window.__capOff=(seg.sc===5||seg.sc===6)?318:352;
  if(window.__capOff!==window.__capOffApplied){window.__capOffApplied=window.__capOff;resize()}
  if(!shown){shown=true;document.body.className='on'}
  requestAnimationFrame(tick);
}
async function poll(){
  try{
    const r=await fetch('status.json?'+Date.now(),{cache:'no-store'});const s=await r.json();
    if(s.scene&&NUM[s.scene])want=s.scene;
    override=s.caption||null;subEl.textContent=s.sub||'';
  }catch(e){}
  setTimeout(poll,500);
}
poll();
requestAnimationFrame(tick);
})();
</script></body></html>
'''

def main():
    s = open(SRC, encoding="utf-8").read()
    # font: shipped file instead of Google Fonts
    s = re.sub(r'<link rel="stylesheet" href="https://fonts\.googleapis\.com[^>]*>',
               '<style>@font-face{font-family:"Exo 2";font-weight:500;font-style:normal;src:url("exo2-500.woff") format("woff")}</style>', s)
    assert "googleapis" not in s
    s = s.replace("<title>LMG Restored</title>", "<title>LMG OS update</title>")
    # page fades in when the first status arrives; no cursor; progress line under the caption
    s = s.replace("html,body{margin:0;height:100%;background:var(--bg);overflow:hidden}",
                  "html,body{margin:0;height:100%;background:var(--bg);overflow:hidden;cursor:none}\n"
                  "body{opacity:0;transition:opacity 1.2s ease}body.on{opacity:1}\n"
                  "#sub{position:absolute;left:0;right:0;top:70%;text-align:center;color:var(--ice);opacity:.72;"
                  "font:500 clamp(12px,1.9vw,16px) \"Exo 2\",system-ui,sans-serif;letter-spacing:.12em;padding:0 16px;pointer-events:none}")
    s = s.replace('<div id="stage"><canvas id="c"></canvas><div id="cap"></div></div>',
                  '<div id="stage"><canvas id="c"></canvas><div id="cap"></div><div id="sub"></div></div>')
    assert 'id="sub"' in s
    # caption position follows the scene (one-line captions sit lower than two-line ones)
    s = s.replace("(H/2+318*S)", "(H/2+(window.__capOff||352)*S)")
    # drop the fixed config + timeline, put the driver in
    s = re.sub(r"const CFG=\{.*?\};\n", "", s, count=1, flags=re.S)
    i = s.index("/* ---------- timeline ---------- */")
    s = s[:i] + DRIVER
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(s)
    print("wrote", OUT, len(s), "bytes")

if __name__ == "__main__":
    main()
