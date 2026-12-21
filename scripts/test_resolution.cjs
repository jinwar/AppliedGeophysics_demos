const assert=require('node:assert/strict');
const src=require('node:fs').readFileSync(require('node:path').join(__dirname,'..','resolution.html'),'utf8');
const {initial,forward}=Function(src.split('<script>')[1].split('// End model')[0]+';return {initial,forward}')();
const near=(a,b)=>assert(Math.abs(a-b)<1e-9,a+' vs '+b);
const g=initial(true),s=initial(false);
const r=forward(g,false);
near(r.t,15);near(r.base,19);near(r.delay,4);
near(r.waves[0].quarter,.25);near(r.waves[1].quarter,.05);
for(const w of r.waves){
 near(w.trace(15)[0],1);near(w.trace(19)[1],-1);
 near(w.trace(17)[2],0);
 near(w.trace(15+w.period/Math.PI/Math.sqrt(2))[0],0);
 for(let j=0;j<38;j+=.01){
  const [top,base,sum]=w.trace(j);near(sum,top+base);
 }
}
assert(Math.abs(r.waves[0].trace(15)[1])>.4);
assert(Math.abs(r.waves[1].trace(15)[1])<1e-8);
const p=forward(g,true);near(p.a,1/7);near(p.b,-48/343);
g.k[1]=16;near(forward(g,true).a,0);near(forward(g,true).b,0);
const t=forward(s,true);near(t.t,150);near(t.delay,20/2.4);
near(t.waves[0].quarter,24);near(t.waves[1].quarter,6);
near(t.a,(2400*2300-2000*2100)/(2400*2300+2000*2100));
s.h=6;near(forward(s,true).delay,5);
s.rho[2]=s.rho[1];s.v[2]=s.v[1];near(forward(s,true).b,0);
console.log('Figure 10, GPR and seismic units, time shifts, Ricker pulses, interference, transmission and zero contrast passed.');
