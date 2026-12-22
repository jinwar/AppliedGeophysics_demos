"""Recreate the diagrams for the MT demo with NumPy and Matplotlib.
Map and section are schematic readings of Feucht et al. (2017),
doi:10.1002/2017JB014474, Figs. 1 and 4, not survey coordinates or model grids.
"""
from pathlib import Path
import numpy as np
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
from matplotlib.ticker import NullLocator, FixedLocator
out=Path(__file__).parent/'figures'
out.mkdir(exist_ok=True)
navy='#123b54';teal='#007b72';rust='#b14b15';blue='#1c64a1';grey='#526a7a'
mpl.rcParams.update({'font.size':13,'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#a1b2b9','axes.labelcolor':navy,'xtick.color':grey,'ytick.color':grey,'axes.titlecolor':navy,'axes.titleweight':'bold','axes.titlesize':15,'axes.titlepad':11,'legend.fontsize':12,'legend.frameon':False,'lines.linewidth':2.6,'axes.axisbelow':True,'svg.fonttype':'none','svg.hashsalt':'mt','savefig.pad_inches':0.16,'text.color':navy,'axes.grid':True,'grid.alpha':.30})
def save(n):
 plt.tight_layout(w_pad=1.6)
 plt.savefig(out/f'{n:02d}.svg',bbox_inches='tight',metadata={'Date':None})
 path=out/f'{n:02d}.svg'
 path.write_text(path.read_text().replace("'DejaVu Sans';","'DejaVu Sans', Arial, sans-serif;"))
 plt.close()
def txt(a,x,y,t,c=navy,s=13,**kw):a.text(x,y,t,ha='center',va='center',color=c,fontsize=s,**kw)
def pins(a,x,y):
 a.scatter(x,y,s=48,c=navy,edgecolors='white',lw=.8,zorder=7,marker='v')
 for i in (13,19):a.scatter(x[i],y[i],s=95,c=rust,edgecolors='white',lw=1,zorder=8,marker='v')
# Approximate locations read from Fig. 1. Longitude increases to the right.
lon=np.array([-108.14,-107.78,-107.47,-107.23,-107.1,-107,-106.89,-106.83,-106.5,-106.19,-105.94,-105.71,-105.56,-105.43,-105.33,-105.22,-105.12,-105.02,-104.85,-104.51,-104.04,-103.56,-103.03])
lat=np.array([39.19,39.02,39.24,39.12,39.26,39.26,39.36,39.36,39.31,39.15,39.19,39.18,39.09,39.11,39.18,39.09,39.13,39.10,39.09,39.12,39.08,39.12,39.11])
f,a=plt.subplots(figsize=(11,4.6))
a.set(xlim=(-109.05,-102.05),ylim=(37.6,40.53),aspect=1.28)
a.set_facecolor('#f5eedb')
a.fill_betweenx([37,38,39,40,41],[-108.7,-108.22,-107.95,-107.7,-107.55],[-105.2,-104.92,-105.07,-105.25,-105.15],color='#d2e8e0')
a.plot([-105.2,-104.92,-105.07,-105.25,-105.15],[37,38,39,40,41],ls='--',color=teal,lw=1.6)
pins(a,lon,lat)
txt(a,-106.53,40.15,'Southern Rocky Mountains',teal,14,weight='bold')
txt(a,-103.62,40.15,'High Plains',navy,14,weight='bold')
for x,y,n,dx,dy in [(-104.99,39.74,'Denver',.48,0),(-104.82,38.83,'Colorado Springs',1.02,-.16),(-106.29,39.25,'Leadville',-.36,.37)]:
 a.scatter(x,y,s=25,color=grey,zorder=6);txt(a,x+dx,y+dy,n,grey,11)
for i,dx in [(13,-.42),(19,.6)]:
 a.annotate(['016','024'][i==19],(lon[i],lat[i]-.04),(lon[i]+dx,38.31 if i==13 else 39.55),ha='center',color=rust,weight='bold',arrowprops={'arrowstyle':'-','color':rust})
a.set_xticks(range(-109,-101),[str(i)+'°W' for i in range(109,101,-1)]);a.set_yticks([38,39,40],['38°N','39°N','40°N'])
txt(a,-105.5,37.84,'▼  MT stations    •    Approximate locations along the Colorado profile',navy,12)
save(1)
f,axs=plt.subplot_mosaic([['a','b'],['a','c']],figsize=(11.6,5.4),width_ratios=[1,1.3])
a,b,c=axs.values()
a.set_title('Station viewed from above');a.set(xlim=(-5.2,5.2),ylim=(-5.1,5));a.axis('off')
a.plot([0,0],[-4,4],color=teal,lw=2);a.plot([-4,4],[0,0],color=teal,lw=2)
a.scatter([0,0,-4,4],[-4,4,0,0],s=100,c=teal,zorder=4)
a.add_patch(Rectangle((-.67,-.37),1.34,.74,fc=navy,zorder=5));txt(a,0,0,'logger','white',10,zorder=6)
a.plot([-2.95,-2.95],[1.4,3.25],color=blue,lw=8,solid_capstyle='round')
a.plot([1.44,3.4],[-2.27,-2.27],color=blue,lw=8,solid_capstyle='round')
a.plot([-2.95,-2.95,-.65],[1.4,.8,0],color=blue,lw=1);a.plot([1.44,.92,.55],[-2.27,-2.27,-.25],color=blue,lw=1)
txt(a,1.27,4,'N  (+x)');txt(a,4,.75,'E  (+y)');txt(a,.65,2.05,'Ex',teal);txt(a,2.1,-.57,'Ey',teal);txt(a,-3.7,2.4,'Hx',blue);txt(a,2.4,-3,'Hy',blue)
txt(a,0,-4.72,'●  Electrodes',teal,12);txt(a,-2.62,-2.2,'Magnetic\nsensors',blue,12)
t=np.linspace(0,40,401)
for ax,is_e in [(b,True),(c,False)]:
 v=sum(amp*(10/T)**(.5 if is_e else 0)*np.cos(2*np.pi*t/T+phase+is_e*np.pi/4) for T,amp,phase in ((10,1,0),(25,.68,.3),(3,.23,2)))
 ax.plot(t,v*(6.283 if is_e else 1),color=teal if is_e else blue)
 ax.set(xlim=(0,40),ylabel='Ex (µV/m)' if is_e else 'Hy (mA/m)')
b.set_title('Simultaneous synthetic records');c.set_xlabel('Time (s)');save(2)
f,A=plt.subplots(1,2,figsize=(11,4.25),sharey=True)
t=np.linspace(-3,13,200)
for ax,k in zip(A,[1,2]):
 ax.set_title('Original source' if k==1 else 'Double the source amplitude')
 for dt,color,title in [(1.25,teal,'Ex / 6.28 µV/m'),(0,blue,'Hy / 1 mA/m')]:
  ax.plot(t,k*np.cos(2*np.pi*(t+dt)/10),color=color,label=title)
  ax.axvline(10-dt,color=color,ls=':',lw=1.3)
 ax.annotate('',(8.75,2.35),(10,2.35),arrowprops=dict(arrowstyle='<->',color=navy,shrinkA=0,shrinkB=0))
 txt(ax,6.6,2.35,'1.25 s',navy,11)
 ax.set(xlim=(-3,13),ylim=(-2.65,2.85),xlabel='Time (s)',xticks=[0,2.5,5,7.5,10,12.5])
A[0].set_ylabel('Scaled field');A[0].legend(loc='lower center');save(3)
def panels():
 fig,axs=plt.subplot_mosaic([['a','b'],['a','c']],figsize=(11.5,5.55),width_ratios=[1,1.45])
 return [axs[k] for k in 'abc']
def curves(b,c,lo,hi):
 for ax in (b,c):
  ax.set_xscale('log');ax.set_xlim(lo,hi*1.6);ax.xaxis.set_minor_locator(NullLocator())
  x=10.**np.arange(np.log10(lo),np.log10(hi)+1)
  ax.set_xticks(x,[f'{v:g}' for v in x],fontsize=11)
 b.set_ylabel('Apparent ρ (Ω·m)');c.set_ylabel('Phase (°)');c.set_xlabel('Period (s)')
a,b,c=panels();z=np.linspace(0,100,200)
for T,col in [(1,blue),(100,rust)]:
 d=.5033*np.sqrt(100*T);a.plot(np.exp(-z/d),z,color=col,label=f'{T} s')
 a.plot([0,np.exp(-1)],[d,d],ls=':',lw=1.6,color=col);a.scatter(np.exp(-1),d,color=col)
 txt(a,.62,d+2,f'{d:.1f} km',col,12)
a.axvline(np.exp(-1),ls='--',lw=1.4,color=grey);a.set(xlim=(0,1.02),ylim=(100,0),xlabel='Amplitude / surface amplitude',ylabel='Depth (km)')
a.set_title('Field decay in 100 Ω·m');a.legend(loc='lower right');curves(b,c,.01,1000)
b.set_title('Sounding at the surface')
for ax,y,dy in [(b,100,40),(c,45,20)]:ax.axhline(y,color=teal);ax.set_ylim(y-dy,y+dy)
save(4)
def mt(T,h,r1,r2):
 w=2*np.pi/T;mu=4e-7*np.pi
 z1,z2=[np.sqrt(1j*w*mu*r) for r in (r1,r2)]
 s=np.tanh(z1*1000*h/r1);z=z1*(z2+z1*s)/(z1+z2*s)
 return abs(z)**2/(mu*w),np.angle(z,deg=True)
a,b,c=panels();curves(b,c,.01,10000);T=np.logspace(-2,4,280)
a.set(xscale='log',xlim=(5,2000),ylim=(40,0),xlabel='Resistivity (Ω·m)',ylabel='Depth (km)')
a.set_title('Three Earth models');b.set_title('Predicted MT soundings')
a.set_xticks([10,100,1000],['10','100','1,000']);a.xaxis.set_minor_locator(NullLocator())
b.set_yscale('log');b.set_ylim(7,1500);b.set_yticks([10,100,1000],['10','100','1,000']);b.yaxis.set_minor_locator(NullLocator())
for r,col,ls in [(10,teal,'-'),(1000,rust,'--'),(100,navy,':')]:
 a.plot([100,100,r,r],[0,10,10,40],color=col,ls=ls)
 for ax,y in zip((b,c),mt(T,10,100,r)):ax.plot(T,y,color=col,ls=ls)
 txt(a,r,27,str(r)+' Ω·m',col,11,rotation=90,bbox=dict(fc='white',ec='none',pad=2))
c.set(ylim=(18,72),yticks=[25,45,65]);save(5)
f,a=plt.subplots(figsize=(11.5,4.8))
a.set(xlim=(-108.4,-102.8),ylim=(63,-12),ylabel='Depth (km)')
a.set_yticks([0,10,20,30,40,50,60]);a.grid(False)
a.axhspan(0,63,fc='#dceaf4');xx=np.linspace(-108.4,-102.8,150);moho=47+4*np.exp(-((xx+105.4)/1.45)**2)-3*np.exp(-((xx+107.3)/.5)**2)
a.fill_between(xx,moho,63,color='#eee7d9')
a.plot(xx,moho,'--',color=grey,lw=1.4)
a.add_patch(Polygon([(-107.88,38),(-107.6,32),(-106.87,28),(-106.52,33),(-106.2,29),(-105.64,29),(-105.49,38),(-105.66,46),(-106.08,49),(-106.6,45),(-106.95,47),(-107.61,44)],fc=teal,ec='none'))
a.add_patch(Polygon([(-105.05,0),(-104.84,4.2),(-103.7,2.4),(-102.8,1),(-102.8,0)],fc=teal))
a.axhline(0,lw=1,color=navy);pins(a,lon,lon*0-1)
for i in (13,19):txt(a,lon[i],-6,['016','024'][i==19],rust,11,weight='bold')
txt(a,-106.86,-6,'Southern Rocky Mountains',navy,13,weight='bold');txt(a,-103.61,-6,'High Plains',navy,13,weight='bold')
txt(a,-106.58,15,'Resistive upper crust',navy,13)
txt(a,-106.68,38.5,'Lower crustal conductor\n< 20 Ω·m over much of the zone','white',11,weight='bold')
txt(a,-104.36,40,'Crust',navy,13);txt(a,-104.4,57,'Upper mantle',navy,13)
a.annotate('Conductive sediments',(-104.5,2.5),(-104.05,16),ha='center',color=teal,fontsize=12,arrowprops=dict(arrowstyle='->',color=teal,lw=1.4))
a.set_xticks(range(-108,-102),[str(i)+'°W' for i in range(108,102,-1)])
txt(a,-106.7,56,'Dashed line = approximate base of crust',grey,11)
save(6)
