// Numerical regression checks for the solver embedded in the offline lab.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {join}=require('node:path');
const src=fs.readFileSync(join(__dirname,'..','gpr.html'),'utf8');
const {example,simulate,ricker,DT,N,station}=Function(src.split('<script>')[1].split('// End physics.')[0]+';return {example,simulate,ricker,DT,N,station}')();
const solve=Function('ricker','function waveSolve('+src.split('function waveSolve(')[1].split('// End GPR wave solver.')[0]+';return waveSolve')(ricker);
function run(m,x=0,end=50){
 const r=solve({layers:m.layers,points:m.points,frequency:m.freq,x,end},()=>{});
 assert(r.recorded.every(Number.isFinite));
 assert.equal(r.frames.length,r.w*r.h*r.nFrames);
 assert.equal(r.recorded.length,r.steps+r.pre+1);
 assert.equal(r.fMHz,m.freq);
 assert(r.peak>0 && r.framePeaks.every(Number.isFinite));
 return r;
}
function peak(r,lo,hi){
 let j=r.pre+Math.ceil(lo/r.dt),p=j;
 for(;j<r.recorded.length && (j-r.pre)*r.dt<=hi;j++){
  if(Math.abs(r.recorded[j])>Math.abs(r.recorded[p]))p=j;
 }
 return {time:(p-r.pre)*r.dt,amp:r.recorded[p]/r.peak};
}
function arrival(r,t,tol=1.3){
 const found=peak(r,t-2,t+2);
 assert(Math.abs(found.time-t)<tol && Math.abs(found.amp)>.0002,JSON.stringify({found,t}));
 return found;
}
const m=example(0),s=run(m);
arrival(s,20);const reflection=arrival(s,37);
assert(reflection.amp>0);
arrival(run(m,1),Math.sqrt(800));
const uniform=run(example(4));
assert(Math.abs(peak(uniform,12,49).amp)<.00005,'spurious boundary echo');
// Match the antenna field to the same unit-peak wavelet as the radargram.
for(const freq of [50,480,1000]){
 const plain=example(4);
 plain.freq=freq;
 const u=freq===480?uniform:run(plain,0,Math.max(8,2000/freq));
 assert.equal(u.pre%u.stride,0,'time zero must be a movie frame');
 const radar=simulate(plain);
 for(let i=0;i<radar.nt;i++){
  const t=i*DT-3;
  assert(Math.abs(radar.data[i*N+station(0)]/.88-ricker(t,freq))<1e-6);
 }
 for(let i=0;i<u.recorded.length;i++){
  const t=(i-u.pre)*u.dt,q=(Math.PI*freq*t/1000)**2;
  assert(Math.abs(u.recorded[i]-(1-2*q)*Math.exp(-q))<5e-5,
   'Ricker mismatch at '+freq+' MHz and '+t+' ns');
 }
}
const center=Math.floor(uniform.w/2);
const k=Math.round((uniform.pre+8/uniform.dt)/uniform.stride)*uniform.w*uniform.h;
for(let z=0;z<uniform.h;z++)for(let i=0;i<center;i++){
 const q=k+z*uniform.w+center;
 assert(Math.abs(uniform.frames[q-i]-uniform.frames[q+i])<=1);
}
m.points[0].a=0;
m.layers[0].sigma=4;
const loss=run(m);
assert(Math.abs(peak(loss,18,22).amp)<.0001);
assert(Math.abs(arrival(loss,37).amp)<.65*reflection.amp);
const layered=example(2),r=run(layered,0,42);
for(const e of simulate(layered).events.filter(e=>e.kind==='layer'))arrival(r,e.t[160]);
console.log('Ricker source, 2D field, pipe moveout, layer echoes, conductivity, zero contrast, symmetry and absorbing boundaries passed.');
