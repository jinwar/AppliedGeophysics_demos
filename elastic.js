// Plane strain, staggered velocity/stress leapfrog. x right, z down.
// Normal stresses on integer nodes. vx, vz offset half a cell in x, z respectively.
// First derivatives in the interior use the fourth-order staggered stencil.
function simulate(h=12,vp=1800,progress=()=>{}){
 const n=420,m=170,N=n*m,src=90,dx=.4,dt=.0001,scale=dt/dx,
       nt=501,nx=126,nz=51,field=nx*nz,top=h/dx|0;
 const zeros=()=>new Float32Array(N);
 const vx=zeros(),vz=zeros(),xx=zeros(),zz=zeros(),xz=zeros(),decay=zeros();
 const data=new Float32Array(nt*48*2),frames=new Float32Array(nt*field*2);
 let peak=0;
 for(let j=0;j<m;j++)for(let i=0;i<n;i++){
   let d=Math.max(0,64-i,i-n+65,j-m+65);
   decay[j*n+i]=Math.exp(-.042*(d/64)**2);
 }
 const A=9/8,B=-1/24;
 for(let step=0;step<=5500;step++){
   for(let j=0;j<m-2;j++){
     const inv=scale/(j<top?1800:2200),iz=j===top-1?scale/2000:inv;
     for(let k=j*n+2,end=(j+1)*n-2;k<end;k++){
       let dzxz=j===0?2*(A*xz[k]+B*xz[k+n]):j===1?A*(xz[k]-xz[k-n])+B*(xz[k+n]+xz[k-n]):A*(xz[k]-xz[k-n])+B*(xz[k+n]-xz[k-2*n]);

       const dzzz=j===0?zz[k+n]-zz[k]:A*(zz[k+n]-zz[k])+B*(zz[k+2*n]-zz[k-n]);
       vx[k]=decay[k]*(vx[k]+inv*(A*(xx[k+1]-xx[k])+B*(xx[k+2]-xx[k-1])+dzxz));
       vz[k]=decay[k]*(vz[k]+iz*(A*(xz[k]-xz[k-1])+B*(xz[k+1]-xz[k-2])+dzzz));
     }
   }
   // Ricker center at t=0, 50 ms of source pre-roll. Vertical line force.
   const u=Math.PI*30*(step*dt-.05);
   if(step<=1000) vz[src]+=(1-2*u*u)*Math.exp(-u*u);
   for(let j=0;j<m-2;j++){
     const rho=j<top?1800:2200,mu=rho*(j<top?250:900)**2*scale,
           C=rho*(j<top?600:vp)**2*scale,L=C-2*mu,
           shear=j===top-1?2/(1/mu+1/(2200*900**2*scale)):mu;
     for(let k=j*n+2,end=(j+1)*n-2;k<end;k++){
       const ex=A*(vx[k]-vx[k-1])+B*(vx[k+1]-vx[k-2]);
       if(!j){
         // Traction-free surface: zz=0, eliminate vertical strain, xz odd across surface.
         xx[k]=decay[k]*(xx[k]+(C-L*L/C)*ex);
       }else{
         const ez=j===1?vz[k]-vz[k-n]:A*(vz[k]-vz[k-n])+B*(vz[k+n]-vz[k-2*n]);
         xx[k]=decay[k]*(xx[k]+C*ex+L*ez);
         zz[k]=decay[k]*(zz[k]+C*ez+L*ex);
       }
       const dzvx=j===0?vx[k+n]-vx[k]:A*(vx[k+n]-vx[k])+B*(vx[k+2*n]-vx[k-n]);
       xz[k]=decay[k]*(xz[k]+shear*(dzvx+A*(vz[k+1]-vz[k])+B*(vz[k+2]-vz[k-1])));
     }
   }
   if(step%250===0)progress(step/5500);
   if(step>=500 && step%10===0){
     const t=step/10-50;
     for(let i=0;i<48;i++){
       const k=src+5*(i+1),p=t*48+i;
       data[p]=vz[k]; data[p+nt*48]=(vx[k]+vx[k-1])/2;
     }
     if(t<nt)for(let j=0;j<nz;j++)for(let i=0;i<nx;i++){
       const k=src+i*2+j*2*n,p=t*field+j*nx+i;
       frames[p]=vz[k];frames[p+field*nt]=(vx[k]+vx[k-1])/2;
       peak=Math.max(peak,Math.abs(frames[p]),Math.abs(frames[p+field*nt]));
     }
   }
 }
 return {data,frames,nx,nz,nt,peak,h,vp};
}
if(typeof module!=='undefined')module.exports=simulate;
else onmessage=({data:[h,v]})=>{
 const result=simulate(h,v,p=>postMessage(p));
 postMessage(result,[result.data.buffer,result.frames.buffer]);
};
