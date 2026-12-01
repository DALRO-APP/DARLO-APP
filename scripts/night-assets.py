"""NIGHT 실측 위치·계산 결과의 투명 PNG/SVG 도표. 조도·안전 지도 아님."""
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.font_manager import FontProperties

ROOT=Path(sys.argv[1]); OUT=ROOT/'assets'; OUT.mkdir(parents=True,exist_ok=True)
D=json.loads((ROOT/'experiments.json').read_text())
NIGHT,PACE,DARK='#7364B1','#849E20','#124B35'
ROAD,INK,GRID='#CFD6D0','#182C22','#DFE6DE'
FONT=Path.home()/'Library/Fonts/SCDream4.otf'
def font(size=14):return FontProperties(fname=FONT,size=size)
def save(fig,name):
    for ext in ['png','svg']:fig.savefig(OUT/f'{name}.{ext}',dpi=180,transparent=True,bbox_inches='tight',pad_inches=.12)
    plt.close(fig)
def style(ax):
    ax.spines[['top','right','left']].set_visible(False);ax.spines['bottom'].set_color(GRID)
    ax.tick_params(length=0,colors=INK);ax.set_axisbelow(True);ax.grid(axis='y',color=GRID)
    for t in ax.get_xticklabels()+ax.get_yticklabels():t.set_fontproperties(font(12))
def base(ax,routes=None):
    lines=[e['xy'] for e in D['edges']];ax.add_collection(LineCollection(lines,colors=ROAD,linewidths=.45))
    a=np.array([p for l in (routes or lines) for p in l]);lo,hi=a.min(0),a.max(0);span=hi-lo
    pad=np.maximum(180,span*.12);ax.set_xlim(lo[0]-pad[0],hi[0]+pad[0]);ax.set_ylim(lo[1]-pad[1],hi[1]+pad[1])
    ax.set_aspect('equal');ax.axis('off')
def route(ax,r,color,label='',endpoints=False):
    a=np.array(r['xy']);ax.plot(a[:,0],a[:,1],color='white',lw=5);ax.plot(a[:,0],a[:,1],color=color,lw=2.8,label=label)
    if endpoints:
        ax.scatter(a[[0,-1],0],a[[0,-1],1],s=32,c=[DARK,NIGHT],zorder=5)
        for p,t in [(a[0],'출발'),(a[-1],'도착')]:ax.annotate(t,p,xytext=(8,5),textcoords='offset points',fontproperties=font(12),color=DARK)

fig,ax=plt.subplots(figsize=(8,4.5));ax.barh([2,1,0],[.7,.2,.1],color=[NIGHT,PACE,DARK],height=.45)
ax.set_yticks([2,1,0],['가로등 근접','지형 경사','정지요인']);ax.set_xlim(0,1)
ax.set_xticks([0,.2,.4,.6,.8,1],['0%','20%','40%','60%','80%','100%']);style(ax)
for y,v in zip([2,1,0],[.7,.2,.1]):ax.text(v+.02,y,f'{v:.0%}',va='center',fontproperties=font(21),color=INK)
save(fig,'01_weights')
fig,ax=plt.subplots(figsize=(9,7));base(ax)
lc=LineCollection([e['xy'] for e in D['edges']],array=np.array([e['coverage'] for e in D['edges']]),cmap='Purples',clim=(0,1),linewidths=.8);ax.add_collection(lc)
lamps=np.array(D['lamps_xy']);ax.scatter(lamps[:,0],lamps[:,1],s=.8,c=NIGHT,alpha=.25)
b=fig.colorbar(lc,ax=ax,shrink=.65);b.set_label('등록 가로등 20m 이내 길이 비율',fontproperties=font(12));save(fig,'02_proximity_map')
pair=D['pairs'][1];runs=[r for r in pair['runs'] if r['alpha']==3]
fig,ax=plt.subplots(figsize=(8,6));base(ax,[r['xy'] for r in runs])
for r,c in zip(runs,[PACE,NIGHT]):route(ax,r,c,f"{r['purpose']}  {r['distance_m']/1000:.2f}km / 근접 {r['light_proximity_ratio']:.1%}",endpoints=r['purpose']=='NIGHT')
ax.legend(loc='lower left',frameon=False,prop=font(12));save(fig,'03_pace_night_routes')
fig,ax=plt.subplots(figsize=(9,4.6));xs=np.arange(3)
for i,(purpose,c) in enumerate([('PACE',PACE),('NIGHT',NIGHT)]):
    vals=[next(r['light_proximity_ratio']*100 for r in p['runs'] if r['purpose']==purpose and r['alpha']==3) for p in D['pairs']]
    bars=ax.bar(xs+(i-.5)*.3,vals,width=.28,label=purpose,color=c);ax.bar_label(bars,fmt='%.1f%%',padding=4,fontproperties=font(13))
ax.set_xticks(xs,['이촌→가족공원','가족공원→남산','이촌→남산']);ax.set_ylim(0,50);ax.set_ylabel('등록 가로등 20m 이내 경로 비율 (%)',fontproperties=font(12));style(ax);ax.legend(frameon=False,prop=font());save(fig,'04_od_comparison')
runs=[r for r in pair['runs'] if r['purpose']=='NIGHT'];fig,axes=plt.subplots(1,3,figsize=(14,5))
for ax,r,c in zip(axes,runs,[PACE,NIGHT,DARK]):
    base(ax,[r['xy'] for r in runs]);route(ax,r,c,endpoints=True)
    ax.set_title(f"α={r['alpha']}   {r['distance_m']/1000:.2f}km\n등록 가로등 근접 {r['light_proximity_ratio']:.1%}",fontproperties=font(14),color=INK)
save(fig,'05_alpha_routes')
loop=next(b for b in D['loops'] if b['purpose']=='NIGHT' and b['start']=='남산 둘레길');fig,axes=plt.subplots(1,3,figsize=(14,5))
for i,(ax,r,c) in enumerate(zip(axes,loop['courses'],[NIGHT,PACE,DARK]),1):
    base(ax,[r['xy'] for r in loop['courses']]);route(ax,r,c);s=r['course']['summary']
    ax.set_title(f"추천 {i}   {s['distance_m']/1000:.2f}km\n근접 {r['light_proximity_ratio']:.1%} / 패널티 {s['environment_penalty']:.3f}",fontproperties=font(14),color=INK)
save(fig,'06_night_loops')
# 실제 등록 가로등 점과 도로 근접 분석 확대도.
center=lamps[np.argmin(np.linalg.norm(lamps-np.array(pair['runs'][2]['xy'][len(pair['runs'][2]['xy'])//2]),axis=1))]
fig,ax=plt.subplots(figsize=(8,5.5));base(ax)
from matplotlib.patches import Circle
for x,y in lamps[np.linalg.norm(lamps-center,axis=1)<140]:
    ax.add_patch(Circle((x,y),20,facecolor=NIGHT,edgecolor=NIGHT,alpha=.18));ax.scatter(x,y,s=18,c=NIGHT)
ax.set_xlim(center[0]-140,center[0]+140);ax.set_ylim(center[1]-100,center[1]+100)
ax.plot([center[0],center[0]+20],[center[1],center[1]],c=DARK,lw=2);ax.annotate('20m 분석 거리',center,xytext=(20,-22),textcoords='offset points',fontproperties=font(13),color=DARK)
save(fig,'07_buffer_detail')
print('NIGHT 통계·GIS 분석 에셋 7종 PNG/SVG 생성')
