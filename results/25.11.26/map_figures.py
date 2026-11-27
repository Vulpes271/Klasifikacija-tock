"""Readable native-grid/object overview; shared geometry, no localization rerun."""
from pathlib import Path
import sys
import numpy as np
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
D=Path(__file__).resolve().parent;ROOT=D.parents[1];sys.path.insert(0,str(D))
from common import *
def draw():
    cfg=read(D/'protocol.json');objects=read(D/'objects.json')['objects'];grid=np.load(D/'maps/three/occupancy.npy');fig,axes=plt.subplots(1,2,figsize=(16,7));extent=[-25,25,-25,25]
    for ax,bounds in zip(axes,[cfg['matcher']['allowed_xyxy'],cfg['matcher']['room_xyxy']]):
        ax.imshow(np.where(grid==100,0,np.where(grid==0,1,.7)),origin='lower',extent=extent,cmap='gray',vmin=0,vmax=1)
        selected=[]
        for label,color in [('fixed','royalblue'),('movable','orangered'),('uncertain','purple')]:
            used=[o for o in objects if o['position_reliable'] and o['permanence']==label and bounds[0]<=o['position']['x']<=bounds[2] and bounds[1]<=o['position']['y']<=bounds[3]];ax.scatter([o['position']['x'] for o in used],[o['position']['y'] for o in used],c=color,s=12,alpha=.6,label=label);selected+=used
        for o in sorted(selected,key=lambda o:-o['observations'])[:12]:
            p=o['position'];ax.annotate(o['id']+' '+o['class'],(p['x'],p['y']),xytext=(3,3),textcoords='offset points',fontsize=6,bbox=dict(fc='white',ec='none',alpha=.65,pad=.3))
        ax.set(xlim=(bounds[0],bounds[2]),ylim=(bounds[1],bounds[3]),aspect='equal',xlabel='x [m]',ylabel='y [m]');ax.legend()
    fig.tight_layout();fig.savefig(D/'primary-map-objects.png',dpi=160);plt.close(fig)
    for name in MAPS:
        g=np.load(D/'maps'/name/'occupancy.npy');fig,ax=plt.subplots(figsize=(9,8));ax.imshow(np.where(g==100,0,np.where(g==0,1,.7)),origin='lower',extent=extent,cmap='gray',vmin=0,vmax=1);b=cfg['matcher']['allowed_xyxy'];ax.set(xlim=(b[0],b[2]),ylim=(b[1],b[3]),aspect='equal',title=name,xlabel='x [m]',ylabel='y [m]');fig.tight_layout();fig.savefig(D/'maps'/name/'overview.png',dpi=140);plt.close(fig)
if __name__=='__main__':draw()
