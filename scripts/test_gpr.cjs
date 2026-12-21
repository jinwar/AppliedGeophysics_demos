// Run with node scripts/test_gpr.cjs. Exercise the same source as the static app.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {join} = require('node:path');
const html = fs.readFileSync(join(__dirname,'..','gpr.html'),'utf8');
const src=html.split('<script>')[1].split('// End physics.')[0];
const {example,simulate,path,prepare,station,N,DT}=Function(src+';return {example,simulate,path,prepare,station,N,DT}')();
function near(x,y,tol=1e-7){assert(Math.abs(x-y)<tol,x+' vs '+y)}
const m=example(0),s=simulate(m),mid=station(0);
const sample=(t,i=mid)=>s.data[Math.round(t/DT)*N+i];
near(sample(3),.88); near(sample(20),-.8); near(sample(37),.2);
near(s.events[2].t[station(1)],20*Math.sqrt(2));
assert.equal(s.window,50);
for(let j=0;j<s.nt;j++)near(s.data[j*N+station(1)],s.data[j*N+station(-1)]);
m.layers[1].k=9;
near(simulate(m).events[1].amp[mid],0);
m.layers[0].sigma=5;
near(simulate(m).events[2].amp[mid],-.8*Math.exp(-2*.1884*5/3));
m.layers[0].k=36;near(simulate(m).events[2].t[mid],40);
const layered=example(2),l=prepare(layered.layers),p=layered.points[1];
near(path(l,p,p.x).t,2*(.55/.15+.9/.1+.55/.06));
const ray=path(l,p,-1.7);
near(ray.nodes.at(-1)[0],p.x);
let prev;
for(let j=1;j<ray.nodes.length;j++){
 const dx=ray.nodes[j][0]-ray.nodes[j-1][0],dz=ray.nodes[j][1]-ray.nodes[j-1][1];
 const slowness=dx/Math.hypot(dx,dz)/l[j-1].v;
 if(prev)near(prev,slowness);
 prev=slowness;
}
const plain=example(4);plain.early=false;
assert(simulate(plain).data.every(x=>x===0));
for(let n=0;n<5;n++){
 const model=example(n),result=simulate(model);
 assert(result.data.every(Number.isFinite));
 for(const e of result.events)assert(Math.max(...e.t)<result.window);
}
console.log('GPR timing, polarity, loss, symmetry, Snell refraction and presets passed.');
