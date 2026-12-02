import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {resolve,dirname} from 'node:path';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
export const ROOT=resolve(import.meta.dir,'..');
export const OUT=resolve(ROOT,'results/semantic-localization-v1');
export const read=(p:string)=>JSON.parse(readFileSync(resolve(ROOT,p),'utf8'));
export function write(p:string,v:any){mkdirSync(dirname(p),{recursive:true});writeFileSync(p,JSON.stringify(v,null,2)+'\n');}
export const sha=(p:string)=>createHash('sha256').update(readFileSync(p)).digest('hex');
export function command(cmd:string,args:string[]){const r=spawnSync(cmd,args,{maxBuffer:300_000_000});assert.equal(r.status,0,String(r.stderr));return r.stdout;}
export function npy(path:string,key?:string){
  const b=key?command('unzip',['-p',resolve(ROOT,path),key+'.npy']):readFileSync(resolve(ROOT,path));
  assert.equal(b.subarray(1,6).toString(),'NUMPY');const start=b[6]===1?10:12,n=start===10?b.readUInt16LE(8):b.readUInt32LE(8),h=b.subarray(start,start+n).toString();
  const dtype=h.match(/'descr': '([^']+)'/)![1],shape=h.match(/'shape': \(([^)]*)\)/)![1].split(',').map(x=>x.trim()).filter(Boolean).map(Number);
  assert(h.includes("'fortran_order': False"));const types:any={'<f8':Float64Array,'<f4':Float32Array,'<i8':BigInt64Array,'<u8':BigUint64Array,'<u4':Uint32Array,'<i4':Int32Array,'<u2':Uint16Array,'|u1':Uint8Array,'|i1':Int8Array,'|b1':Uint8Array};assert(types[dtype],dtype);
  return {data:new types[dtype](Uint8Array.from(b.subarray(start+n)).buffer),shape,dtype};
}
export function csv(path:string):any[]{
  const text=readFileSync(resolve(ROOT,path),'utf8'),rows:string[][]=[];let row:string[]=[],value='',quoted=false;
  for(let i=0;i<text.length;i++){const c=text[i];if(c==='"'){if(quoted&&text[i+1]==='"'){value+='"';i++;}else quoted=!quoted;}else if(c===','&&!quoted){row.push(value);value='';}else if(c==='\n'&&!quoted){row.push(value.replace(/\r$/,''));if(row.some(v=>v))rows.push(row);row=[];value='';}else value+=c;}if(value||row.length){row.push(value);rows.push(row);}const head=rows.shift()!;return rows.map(r=>Object.fromEntries(head.map((k,i)=>[k,r[i]??''])));
}
export function csvwrite(path:string,rows:any[]){assert(rows.length);const keys=Object.keys(rows[0]),quote=(v:any)=>v===null||v===undefined?'':/[",\n]/.test(String(v))?'"'+String(v).replaceAll('"','""')+'"':String(v);writeFileSync(path,keys.join(',')+'\n'+rows.map(r=>keys.map(k=>quote(r[k])).join(',')).join('\n')+'\n');}
export const wrap=(v:number)=>Math.atan2(Math.sin(v),Math.cos(v));
function matrix(q:number[],t:number[]){const[a,b,c,d]=q,k=2/q.reduce((s,v)=>s+v*v,0);return[1-k*(b*b+c*c),k*(a*b-c*d),k*(a*c+b*d),t[0],k*(a*b+c*d),1-k*(a*a+c*c),k*(b*c-a*d),t[1],k*(a*c-b*d),k*(b*c+a*d),1-k*(a*a+b*b),t[2],0,0,0,1];}
const eye=()=>[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
function mul(a:number[],b:number[]){const r=Array(16).fill(0);for(let i=0;i<4;i++)for(let j=0;j<4;j++)for(let k=0;k<4;k++)r[i*4+j]+=a[i*4+k]*b[k*4+j];return r;}
export function inverse(a:number[]){return[a[0],a[4],a[8],-(a[0]*a[3]+a[4]*a[7]+a[8]*a[11]),a[1],a[5],a[9],-(a[1]*a[3]+a[5]*a[7]+a[9]*a[11]),a[2],a[6],a[10],-(a[2]*a[3]+a[6]*a[7]+a[10]*a[11]),0,0,0,1];}
export function transform(records:any[],parent:string,child:string){const queue:any[]=[[parent,eye()]],seen=new Set();while(queue.length){const[n,m]=queue.shift();if(n===child)return m;if(seen.has(n))continue;seen.add(n);for(const r of records){const a=matrix('xyzw'.split('').map(k=>r.rotation[k]),'xyz'.split('').map(k=>r.translation[k]));if(r.parent===n)queue.push([r.child,mul(m,a)]);if(r.child===n)queue.push([r.parent,mul(m,inverse(a))]);}}throw Error(child);}
export function poses(path:string){let last=0,offset=0;return readFileSync(resolve(ROOT,path),'utf8').trim().split('\n').map(l=>{const v=l.trim().split(/\s+/).map(Number),[x,y,z,w]=v.slice(4,8);const yaw=Math.atan2(2*(w*z+x*y),1-2*(y*y+z*z));if(yaw-last>Math.PI)offset-=2*Math.PI;if(yaw-last< -Math.PI)offset+=2*Math.PI;last=yaw;return[v[0],v[1],v[2],yaw+offset];});}
export function pose(table:number[][],t:number){let l=0,r=table.length;while(l<r){const m=(l+r)>>1;if(table[m][0]<=t)l=m+1;else r=m;}const a=table[Math.max(0,l-1)],b=table[Math.min(table.length-1,l)];if(t<table[0][0]||t>table.at(-1)![0]||b[0]-a[0]>.15)return null;const f=b[0]===a[0]?0:(t-a[0])/(b[0]-a[0]);return[a[1]+f*(b[1]-a[1]),a[2]+f*(b[2]-a[2]),wrap(a[3]+f*(b[3]-a[3]))];}
export const yaml=(path:string)=>Bun.YAML.parse(readFileSync(resolve(ROOT,path),'utf8')) as any;
export function closest(a:ArrayLike<number>,v:number){let l=0,r=a.length;while(l<r){const m=(l+r)>>1;if(a[m]<v)l=m+1;else r=m;}if(!l)return 0;if(l===a.length)return l-1;return v-a[l-1]<=a[l]-v?l-1:l;}
export function projection(ranges:any,scan:number,B:number,t:number,imageT:number,laser:any,base:number[],cameraInv:number[],intrinsic:any,odom:number[][]){
  const cp=pose(odom,imageT),result:any[]=[];if(!cp)return result;const cc=Math.cos(cp[2]),cs=Math.sin(cp[2]);
  for(let b=0;b<B;b++){const r=ranges[scan*B+b];if(!(Number.isFinite(r)&&r>laser.range_min&&r<laser.range_max))continue;const p=pose(odom,t+b*laser.time_increment);if(!p)continue;
    const a=laser.angle_min+b*laser.angle_increment,px=r*Math.cos(a),py=r*Math.sin(a),lx=base[0]*px+base[1]*py+base[3],ly=base[4]*px+base[5]*py+base[7],lz=base[8]*px+base[9]*py+base[11],c=Math.cos(p[2]),sn=Math.sin(p[2]);
    const dx=p[0]+c*lx-sn*ly-cp[0],dy=p[1]+sn*lx+c*ly-cp[1],ax=cc*dx+cs*dy,ay=-cs*dx+cc*dy;
    const xx=cameraInv[0]*ax+cameraInv[1]*ay+cameraInv[2]*lz+cameraInv[3],yy=cameraInv[4]*ax+cameraInv[5]*ay+cameraInv[6]*lz+cameraInv[7],zz=cameraInv[8]*ax+cameraInv[9]*ay+cameraInv[10]*lz+cameraInv[11];if(zz<=0)continue;
    const x=xx/zz,y=yy/zz,r2=x*x+y*y,[k1,k2,p1,p2,k3]=intrinsic.distortion_coefficients,rad=1+k1*r2+k2*r2*r2+k3*r2*r2*r2;
    const u=intrinsic.K[0]*(x*rad+2*p1*x*y+p2*(r2+2*x*x))+intrinsic.K[2],v=intrinsic.K[4]*(y*rad+p1*(r2+2*y*y)+2*p2*x*y)+intrinsic.K[5];
    if(u>=0&&u<640&&v>=0&&v<480)result.push({beam:b,u,v,range:r});
  }return result;
}
