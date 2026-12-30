// WGSL for the PRESENCE renderer. Linear Rec.709 radiance, metres, reversed infinite depth.
export const common = /* wgsl */ `
diagnostic(off,derivative_uniformity);
struct Frame {
  view:mat4x4f, proj:mat4x4f, vp:mat4x4f, invVP:mat4x4f, prevVP:mat4x4f, vpNJ:mat4x4f, sh0:mat4x4f, sh1:mat4x4f,
  cam:vec4f, sunDir:vec4f, sunE:vec4f, shInfo:vec4f, wind:vec4f, prevWind:vec4f, misc:vec4f, res:vec4f,
  br:array<vec4f,8>, brP:array<vec4f,8>, cush:array<vec4f,3>, feet:array<vec4f,2>, opt:vec4f, gi:vec4f };
@group(0) @binding(0) var<uniform> F:Frame;
const PI=3.14159265;
fn octD(e:vec2f)->vec3f{ var n=vec3f(e,1.-abs(e.x)-abs(e.y)); let t=max(-n.z,0.); n.x+=select(t,-t,n.x>=0.); n.y+=select(t,-t,n.y>=0.); return normalize(n); }
fn octE(n0:vec3f)->vec2f{ let n=n0/(abs(n0.x)+abs(n0.y)+abs(n0.z)); let s=select(vec2f(-1.),vec2f(1.),n.xy>=vec2f(0.)); return select(n.xy,(1.-abs(n.yx))*s,n.z<0.); }
fn h13(p:vec3f)->f32{ var q=fract(p*.1031); q+=dot(q,q.zyx+31.32); return fract((q.x+q.y)*q.z); }
fn vn(p:vec3f)->f32{ let i=floor(p); let f=fract(p); let u=f*f*(3.-2.*f); return mix(mix(mix(h13(i),h13(i+vec3f(1,0,0)),u.x),mix(h13(i+vec3f(0,1,0)),h13(i+vec3f(1,1,0)),u.x),u.y),mix(mix(h13(i+vec3f(0,0,1)),h13(i+vec3f(1,0,1)),u.x),mix(h13(i+vec3f(0,1,1)),h13(i+vec3f(1,1,1)),u.x),u.y),u.z); }
fn ign(p:vec2f,f:f32)->f32{ return fract(52.9829189*fract(dot(p+5.588238*f,vec2f(.06711056,.00583715)))); }
fn eq(d:vec3f)->vec2f{ return vec2f(atan2(d.x,-d.z)/(2.*PI)+.5,acos(clamp(d.y,-1.,1.))/PI); }
fn e5(v:u32)->vec3f{ return vec3f(f32(v&511u),f32((v>>9u)&511u),f32((v>>18u)&511u))*exp2(f32(v>>27u)-24.); }
// ports of sim/src/wind.h and terrain.h
const WK=.0981747704;
fn windAt(p:vec3f,ph:vec4f)->vec3f{ let X=(p.x-ph.x)*WK; let Z=(p.z-ph.y)*WK; let T=ph.w*WK;
  let g=.45*sin(3.*X+Z+.7)+.30*sin(5.*X-3.*Z+2.*T+2.1)+.22*sin(9.*X+4.*Z-3.*T+4.)+.13*sin(14.*X-11.*Z+7.*T+1.1);
  let m=max(1.+.62*g+.18*g*g,.35); let hh=clamp((p.y+.3)/3.5,.05,1.6); let s=ph.z*m*(.45+.55*sqrt(hh));
  let cx=.22*sin(11.*X+7.*Z+5.*T)+.12*sin(19.*X-13.*Z-9.*T+1.7); let cy=.12*sin(13.*X-9.*Z+8.*T+.6)+.07*sin(23.*X+17.*Z-12.*T);
  return vec3f(s*(.94-.341*cx),s*cy,s*(.341+.94*cx)); }
fn bed(x:f32,z:f32)->bool{ let w=.18*sin(z*.9+.5)+.08*sin(z*2.3); let q=vec2f(x+3.3,z+5.2); let an=atan2(q.y,q.x); return length(q)<.62+.10*sin(3.*an+.7)+.05*sin(7.*an)||x< -5.75+w||x>5.45+w*1.3||z< -9.+.25*sin(x*.7+1.)+.1*sin(x*1.9); }
fn lawnH(x:f32,z:f32)->f32{ let a=.0115*sin(.83*x+.47*z+1.3)+.0085*sin(-.61*x+1.21*z+.4)+.0055*sin(2.17*x+1.33*z+2.1)+.0030*sin(-3.1*x+3.7*z+5.2); let t=clamp((-3.-z)/.35,0.,1.); return -.05+a*t*t*(3.-2.*t); }
// vegetation: x flexibility, y leaf weight (0 at the stem), z touch branch id/8, w position along that branch
fn sway(p:vec3f,w:vec4f,ph:vec4f,prev:bool)->vec3f{
  if(w.x+w.y<=0.){ return p; }
  let v=windAt(p,ph); let sp=length(v); let T=ph.w*WK; var d=vec3f(0.); let id=i32(round(w.z*8.));
  if(id>0){ let b=select(F.br[id-1],F.brP[id-1],prev); d+=b.xyz*w.w*w.w; }
  else { let q=p.x*2.1+p.z*1.7+p.y*1.3; d+=w.x*(v*.024+vec3f(.94,-.12,.34)*sp*.011*sin(T*97.+q)+vec3f(-.34,.10,.94)*sp*.007*sin(T*131.+q*1.7)); }
  let h=h13(floor(p*23.)+.5)*6.28; d+=w.y*sp*.0017*vec3f(sin(T*211.+h+p.y*9.),1.4*sin(T*257.+h*2.+p.x*11.),sin(T*233.+h*3.));
  return p+d; }
struct Mat { color:vec4f, a:vec4f, b:vec4f }; // color.rgb,metal | rough scale, uv scale, layer, tex(-1 none,0,1) | type, alpha, 0,0
struct Draw { m:mat4x4f, pm:mat4x4f, i:vec4f };  // i: material, atlas(-1 vertex light, -2 dynamic), flags
`;
export const probes = /* wgsl */ `
struct SH { c:array<vec4f,9> };
@group(1) @binding(10) var<storage,read> shIn:array<SH>;
@group(1) @binding(11) var<storage,read> shOut:array<SH>;
fn shE(c:array<vec4f,9>,n:vec3f)->vec3f{ return max(c[0].rgb*.282095+.488603*(c[1].rgb*n.y+c[2].rgb*n.z+c[3].rgb*n.x)+1.092548*(c[4].rgb*n.x*n.y+c[5].rgb*n.y*n.z+c[7].rgb*n.x*n.z)+c[6].rgb*.315392*(3.*n.z*n.z-1.)+c[8].rgb*.546274*(n.x*n.x-n.y*n.y),vec3f(0.)); }
fn addP(a:ptr<function,array<vec4f,9>>,b:array<vec4f,9>,w:f32){ for(var i=0;i<9;i++){ (*a)[i]+=b[i]*w; } }
fn probeSH(p:vec3f)->array<vec4f,9>{ var r:array<vec4f,9>; let k=smoothstep(-.45,.25,p.z);
  if(k>0.){ let q=clamp((p-vec3f(-5.,.35,.5))/vec3f(1.667,1.05,1.5),vec3f(0.),vec3f(5.999,1.999,3.999)); let b=vec3i(q); let f=fract(q);
    for(var i=0;i<8;i++){ let o=vec3i(i&1,(i>>1)&1,i>>2); let w=mix(1.-f,f,vec3f(o)); let g=b+o; addP(&r,shIn[(g.y*5+g.z)*7+g.x].c,w.x*w.y*w.z*k); } }
  if(k<1.){ let q=clamp((p-vec3f(-6.2,.3,-9.6))/vec3f(1.7714,1.15,1.3143),vec3f(0.),vec3f(6.999,1.999,6.999)); let b=vec3i(q); let f=fract(q);
    for(var i=0;i<8;i++){ let o=vec3i(i&1,(i>>1)&1,i>>2); let w=mix(1.-f,f,vec3f(o)); let g=b+o; addP(&r,shOut[(g.y*8+g.z)*8+g.x].c,w.x*w.y*w.z*(1.-k)); } }
  return r; }
`;
export const gbuffer =
  common +
  probes +
  /* wgsl */ `
@group(1) @binding(0) var<storage,read> mats:array<Mat>;
@group(1) @binding(1) var<storage,read> draws:array<Draw>;
@group(1) @binding(2) var sm:sampler;
@group(1) @binding(3) var tA2:texture_2d_array<f32>;
@group(1) @binding(4) var tN2:texture_2d_array<f32>;
@group(1) @binding(5) var tA1:texture_2d_array<f32>;
@group(1) @binding(6) var tN1:texture_2d_array<f32>;
@group(1) @binding(7) var lm0:texture_2d<f32>;
@group(1) @binding(8) var lm1:texture_2d<f32>;
@group(1) @binding(9) var lm2:texture_2d<f32>;
@group(1) @binding(12) var smC:sampler;
struct VIn { @location(0) pos:vec3f, @location(1) nrm:vec2f, @location(2) uv:vec2f, @location(3) ext:u32, @location(4) tint:vec4f, @location(5) wind:vec4f, @builtin(instance_index) ii:u32 };
struct V { @builtin(position) p:vec4f, @location(0) w:vec3f, @location(1) n:vec3f, @location(2) uv:vec2f, @location(3) irr:vec3f, @location(4) tint:vec3f, @location(5) c:vec4f, @location(6) pc:vec4f, @location(7) @interpolate(flat) di:u32 };
// The seat follows the underside of the buttocks and thighs: a limit surface through the simulated contact points
fn cushion(p0:vec3f)->vec3f{ var p=p0; let c0=F.cush[0]; if(p.x< -2.12||p.x>.12||p.z<3.72||p.z>4.66||p.y<.28||p.y>.50){ return p; }
  for(var i=1;i<3;i++){ let c=F.cush[i]; let on=smoothstep(0.,.02,max(c0.w,c.w)); if(on<=0.){ continue; } let t=clamp((c0.z-p.z)/max(c0.z-c.z,.05),-1.5,2.4); let r=mix(.125,.088,clamp(t,0.,1.)); let dx=abs(p.x-mix(c0.x+sign(c.x-c0.x)*.075,c.x,max(t,0.)));
    let k=min(dx/r,.94); let lim=.424-mix(c0.w,c.w,clamp(t,0.,1.4))+r*(1.-sqrt(1.-k*k))+max(dx-.94*r,0.)*.75+max(-t-.45,0.)*.30; let d=p.y-lim; p.y-=on*.5*(d+sqrt(d*d+.00012)); }
  return vec3f(p.x,max(p.y,.285),p.z); }
@vertex fn vs(v:VIn)->V { var o:V; let D=draws[v.ii]; let at=i32(D.i.y); var p=v.pos; var q=v.pos; var n=octD(v.nrm);
  if(at==0||at==-3){ p=cushion(p); if(p.y!=q.y){ let e=.012; let hx=cushion(q+vec3f(e,0.,0.)).y-p.y; let hz=cushion(q+vec3f(0.,0.,e)).y-p.y; n=normalize(n-vec3f(hx,0.,hz)/e*n.y); q=p; } }
  if(at==-1){ p=sway(v.pos,v.wind,F.wind,false); q=sway(v.pos,v.wind,F.prevWind,true); }
  let w=D.m*vec4f(p,1.); o.w=w.xyz; o.n=(D.m*vec4f(n,0.)).xyz; o.p=F.vp*w; o.c=F.vpNJ*w; o.pc=F.prevVP*(D.pm*vec4f(q,1.));
  o.uv=v.uv; o.tint=v.tint.rgb*v.tint.rgb*2.; o.di=v.ii; o.irr=vec3f(0.); if(at>=0){ o.irr=vec3f(f32(v.ext&65535u)/65535.,f32(v.ext>>16u)/65535.,0.); } else if(at==-1||at==-3){ o.irr=e5(v.ext); } return o; }
struct G { @location(0) a:vec4f, @location(1) n:vec4f, @location(2) l:vec4f, @location(3) v:vec2f };
fn pack(alb:vec3f,ty:f32,n:vec3f,r:f32,m:f32,irr:vec3f,ao:f32,c:vec4f,pc:vec4f)->G { var g:G; g.a=vec4f(sqrt(clamp(alb,vec3f(0.),vec3f(1.))),(ty+.5)/16.); g.n=vec4f(octE(n),r,m); g.l=vec4f(min(irr,vec3f(6e4)),ao); let a=c.xy/c.w; let b=pc.xy/pc.w; g.v=(a-b)*vec2f(.5,-.5); return g; }
fn bump(N:vec3f,p:vec3f,uv:vec2f,t:vec2f)->vec3f{ let a=dpdx(p); let b=dpdy(p); let c=dpdx(uv); let d=dpdy(uv); let bp=cross(b,N); let ap=cross(N,a); let T=bp*c.x+ap*d.x; let B=bp*c.y+ap*d.y; let k=inverseSqrt(max(max(dot(T,T),dot(B,B)),1e-20)); let z=sqrt(max(1.-dot(t,t),.05)); return normalize(T*k*t.x+B*k*t.y+N*z); }
// linen that has been sat on: short irregular creases, strongest in patches (height in metres over cloth coordinates in metres)
fn crease(q:vec2f)->f32{ let w=q+.045*vec2f(vn(vec3f(q*9.,1.)),vn(vec3f(q*9.,5.))); let m=smoothstep(.38,.72,vn(vec3f(q*5.,8.))); let a=1.-abs(2.*vn(vec3f(w.x*13.,w.y*6.,3.))-1.); let b=1.-abs(2.*vn(vec3f(w.x*8.,w.y*25.,6.))-1.); let a2=a*a; let b2=b*b; return m*(.0016*a2*a+.0008*b2*b)+.0065*vn(vec3f(q*5.5,2.))+.0022*vn(vec3f(w.x*17.,w.y*9.,4.)); }
@fragment fn fs(i:V,@builtin(front_facing) ff:bool)->G { let D=draws[i.di]; let M=mats[u32(D.i.x)]; let ty=M.b.x; var N=normalize(i.n); let two=ty==2.; 
  let uv=vec2f(i.uv.x,-i.uv.y)*M.a.y; var alb=M.color.rgb*i.tint; var rough=M.a.x; var ao=1.; var al=1.; var t=vec2f(0.); let L=i32(M.a.z);
  if(M.a.w==0.){ let A=textureSample(tA2,sm,uv,L); let B=textureSample(tN2,sm,uv,L); alb=A.rgb*i.tint; t=B.xy*2.-1.; rough=B.z; } else if(M.a.w==1.){ let A=textureSample(tA1,sm,uv,L); let B=textureSample(tN1,sm,uv,L); alb=A.rgb*i.tint; al=A.a; t=B.xy*2.-1.; rough=B.z; }
  let gN=N; if(ty==1.&&M.a.w==1.&&L>=9&&L<=11){ let q=i.uv; let e=.0025; let h=crease(q); let g=vec2f(crease(q+vec2f(e,0.))-h,crease(q+vec2f(0.,e))-h)/e; t-=g; ao=1.-min(.35*dot(g,g)*3.,.25); }
  if(M.a.w==0.&&L==4){ t*=1.25; }
  if(M.a.w>=0.){ N=bump(N,i.w,vec2f(uv.x,-uv.y),t); }
  let tdx=dpdx(uv)*1024.; let tdy=dpdy(uv)*1024.; let lod=.5*log2(max(max(dot(tdx,tdx),dot(tdy,tdy)),1e-6));
  // a shrunken cut-out holds coverage, not shape: thresholding it would delete fine foliage
  if(M.b.y>0.){ let s=mix(clamp((al-.42)/max(fwidth(al),.02)+.5,0.,1.),min(al*1.2,1.),smoothstep(.3,2.,lod)); if(s<=ign(i.p.xy,F.misc.y)*.98+.01){ discard; } }
  if(two&&!ff){ N=-N; if(M.a.w<0.){ alb=mix(alb,alb*vec3f(1.9,1.75,2.3)+.012,.75); rough=.62; } } // only olive leaves have a silvery underside
  // occupancy: slow roughness drift, faint polish in walkways, dust near skirtings
  var irr:vec3f; let at=i32(D.i.y); let S=probeSH(i.w+gN*.12);
  if(at==0){ irr=textureSampleLevel(lm0,smC,vec2f(i.irr.x,1.-i.irr.y),0.).rgb; } else if(at==1){ irr=textureSampleLevel(lm1,smC,vec2f(i.irr.x,1.-i.irr.y),0.).rgb; } else if(at==2){ irr=textureSampleLevel(lm2,smC,vec2f(i.irr.x,1.-i.irr.y),0.).rgb; } else if(at==-1||at==-3){ irr=i.irr; } else { irr=shE(S,N); }
  if(at>=0||at==-3){ let r=shE(S,N)/max(shE(S,gN),vec3f(.02)); irr*=clamp(r,vec3f(.55),vec3f(1.6)); if(ty==1.&&M.a.w==1.&&L>=9){ irr=max(irr,shE(S,N)*.62); } if(i.w.y<.02&&i.w.z>0.){ let f=vn(vec3f(i.w.xz*1.7,3.))*.6+vn(vec3f(i.w.xz*7.3,9.))*.4; rough=clamp(rough*(.80+.36*f),.12,1.); let e=min(min(5.49-abs(i.w.x),6.98-i.w.z),1.); alb=mix(alb,vec3f(.42,.39,.35),.10*exp(-e*22.)); } }
  if(at==-1&&!two){ let r=dot(shE(S,N),vec3f(.3,.6,.1))/max(dot(shE(S,gN),vec3f(.3,.6,.1)),.02); irr*=clamp(r,.4,1.8); let cav=clamp(1.-dot(t,t)*1.3,.5,1.); alb*=cav; ao=min(ao,cav); } // bark: relief finer than the per-vertex bake
  if(M.color.w>.5){ irr=shE(S,N); } // metals have no diffuse bake
  // ground under the turf: fades into the mean colour of the blades as the drawn blades thin out with distance
  if(ty==3.){ let k=smoothstep(1.2,7.,distance(i.w,F.cam.xyz)); let st=max(vn(vec3f(i.w.x*260.+i.w.z*40.,i.w.z*34.,6.)),vn(vec3f(i.w.x*36.,i.w.z*240.-i.w.x*60.,8.))); /* runners and dead clippings in the shade of the blades */ let thatch=mix(vec3f(.013,.015,.007),vec3f(.060,.050,.026),smoothstep(.62,.92,st))*(.6+.8*vn(vec3f(i.w.xz*38.,2.))); let earth=vec3f(.052,.036,.026)*(.6+.8*vn(vec3f(i.w.xz*21.,4.))); alb=select(mix(thatch,vec3f(.105,.145,.036)*(.7+.6*vn(vec3f(i.w.xz*.9,5.))),k),earth,bed(i.w.x,i.w.z)); ao=mix(.42,.72,k); N=normalize(mix(N,vec3f(0.,1.,0.),k)); }
  // geometric specular antialiasing
  let dn=fwidth(N); rough=sqrt(clamp(rough*rough+min(dot(dn,dn)*.35,.18),.0009,1.));
  return pack(alb,ty,N,rough,M.color.w,irr,select(ao,-ao,at>=0||at==-3),i.c,i.pc); }
`;
export const turf =
  common +
  /* wgsl */ `
struct Inst { p:vec4f, q:vec4f }; // xyz,rot | tile, edge, keep fraction
@group(1) @binding(0) var<storage,read> inst:array<Inst>;
@group(1) @binding(1) var lm2:texture_2d<f32>;
@group(1) @binding(2) var smC:sampler;
struct V { @builtin(position) p:vec4f, @location(0) w:vec3f, @location(1) n:vec3f, @location(2) tint:vec3f, @location(3) c:vec4f, @location(4) pc:vec4f, @location(5) f:f32 };
fn place(p0:vec3f,root:vec2f,f:f32,I:Inst,ph:vec4f)->vec3f{ let c=cos(I.p.w); let s=sin(I.p.w); let R=mat2x2f(c,-s,s,c); let r=R*root+I.p.xz; let k=1.+(I.q.z-1.)*.55; var o=vec3f((p0.x-root.x)*k,p0.y,(p0.z-root.y)*k); let xz=R*o.xz; var h=.50+.72*vn(vec3f(r*1.9,1.))+.52*vn(vec3f(r*6.5,4.)); h*=1.-.42*smoothstep(.55,.82,vn(vec3f(r*.55+7.,2.))); h*=mix(.55,1.,smoothstep(.65,1.6,length(r-vec2f(-3.3,-5.2)))); if(bed(r.x,r.y)||r.y>-3.01){ h=0.; }
  var press=0.; var push=vec2f(0.); for(var i=0;i<2;i++){ let d=r-F.feet[i].xz; let a=exp(-dot(d,d)*70.)*F.feet[i].w; press=max(press,a); push+=normalize(d+1e-4)*a; }
  let v=windAt(vec3f(r.x,.1,r.y),ph); let ff=f*f; let bend=v.xz*.0016+vec2f(sin(ph.w*WK*173.+r.x*31.+r.y*17.),sin(ph.w*WK*151.+r.y*29.))*length(v)*.0007;
  let y=o.y*h*(1.-.82*press*f); return vec3f(r.x+xz.x+bend.x*ff+push.x*ff*.022,lawnH(r.x,r.y)-.010+y-(1.-step(.01,h)),r.y+xz.y+bend.y*ff+push.y*ff*.022); }
@vertex fn vs(@location(0) pos:vec3f,@location(1) nrm:vec2f,@location(2) tint:vec4f,@location(3) wind:vec4f,@builtin(instance_index) ii:u32)->V{ var o:V; let I=inst[ii]; let root=wind.yz*.6-.3; let w=place(pos,root,wind.x,I,F.wind); let q=place(pos,root,wind.x,I,F.prevWind); let c=cos(I.p.w); let s=sin(I.p.w); let n0=octD(nrm); let nx=mat2x2f(c,-s,s,c)*n0.xz;
  o.w=w; o.n=normalize(vec3f(nx.x,n0.y,nx.y)); o.p=F.vp*vec4f(w,1.); o.c=F.vpNJ*vec4f(w,1.); o.pc=F.prevVP*vec4f(q,1.); let tr=length(w.xz-vec2f(-3.3,-5.2)); let pn=vn(vec3f(w.xz*.9,5.)); let fine=vn(vec3f(w.xz*5.5,3.)); let patchy=(.46+.74*pn+.55*(fine-.5))*(1.+.05*sin(w.x*11.4+.3*sin(w.z*.8))); let dry=clamp(smoothstep(.52,.80,vn(vec3f(w.xz*.55+7.,2.))+.22*(fine-.5))+.55*smoothstep(1.7,.6,tr),0.,1.); o.tint=tint.rgb*tint.rgb*2.*patchy*mix(vec3f(1.),vec3f(1.95,1.22,.98),dry*.92)*vec3f(1.05,.95,1.10); o.f=wind.x; return o; }
struct G { @location(0) a:vec4f, @location(1) n:vec4f, @location(2) l:vec4f, @location(3) v:vec2f };
@fragment fn fs(i:V,@builtin(front_facing) ff:bool)->G{ var N=normalize(i.n); if(!ff){ N=-N; } N=normalize(mix(N,vec3f(0.,1.,0.),mix(.35,.82,smoothstep(1.5,9.,distance(i.w,F.cam.xyz))))); let irr=textureSampleLevel(lm2,smC,vec2f((i.w.x+7.)/14.,1.-(-i.w.z-3.)/7.25),0.).rgb; var g:G; let occ=mix(.32,1.,i.f); g.a=vec4f(sqrt(i.tint),3.5/16.); g.n=vec4f(octE(N),.72,0.); g.l=vec4f(irr*occ,occ); g.v=(i.c.xy/i.c.w-i.pc.xy/i.pc.w)*vec2f(.5,-.5); return g; }
`;
// ---- body: morph + skin in compute, then an ordinary vertex buffer
export const skin = /* wgsl */ `
@group(0) @binding(0) var<storage,read> src:array<u32>;
@group(0) @binding(1) var<storage,read> bones:array<mat4x4f>; // 80 current, 80 previous
@group(0) @binding(2) var<storage,read_write> dst:array<u32>;
struct P { n:u32, nrm:u32, tan:u32, uv:u32, jo:u32, we:u32, s0:u32, s0n:u32, s1:u32, s1n:u32, s2:u32, s2n:u32, w:vec4f };
@group(0) @binding(3) var<uniform> p:P;
fn f(i:u32)->f32{ return bitcast<f32>(src[i]); }
fn v3(o:u32,i:u32)->vec3f{ return vec3f(f(o+i*3u),f(o+i*3u+1u),f(o+i*3u+2u)); }
fn octD(e:vec2f)->vec3f{ var n=vec3f(e,1.-abs(e.x)-abs(e.y)); let t=max(-n.z,0.); n.x+=select(t,-t,n.x>=0.); n.y+=select(t,-t,n.y>=0.); return normalize(n); }
fn octE(n0:vec3f)->vec2f{ let n=n0/(abs(n0.x)+abs(n0.y)+abs(n0.z)); let s=select(vec2f(-1.),vec2f(1.),n.xy>=vec2f(0.)); return select(n.xy,(1.-abs(n.yx))*s,n.z<0.); }
@compute @workgroup_size(64) fn main(@builtin(global_invocation_id) g:vec3u){ let i=g.x+g.y*4194240u; if(i>=p.n){ return; }
  var q=v3(0u,i); let n0=v3(p.nrm,i); var n=n0; let T=vec4f(f(p.tan+i*4u),f(p.tan+i*4u+1u),f(p.tan+i*4u+2u),f(p.tan+i*4u+3u));
  if(p.w.x>0.){ q+=p.w.x*v3(p.s0,i); n+=p.w.x*(octD(unpack2x16snorm(src[p.s0n+i]))-n0); } if(p.w.y>0.){ q+=p.w.y*v3(p.s1,i); n+=p.w.y*(octD(unpack2x16snorm(src[p.s1n+i]))-n0); } if(p.w.z>0.){ q+=p.w.z*v3(p.s2,i); n+=p.w.z*(octD(unpack2x16snorm(src[p.s2n+i]))-n0); }
  let j=src[p.jo+i]; let w=unpack4x8unorm(src[p.we+i]); var M=mat4x4f(); var Q=mat4x4f(); for(var k=0u;k<4u;k++){ if(w[k]>0.){ let b=(j>>(8u*k))&255u; M+=bones[b]*w[k]; Q+=bones[b+80u]*w[k]; } }
  let a=(M*vec4f(q,1.)).xyz; let b=(Q*vec4f(q,1.)).xyz; let N=normalize((M*vec4f(n,0.)).xyz); let Ta=normalize((M*vec4f(T.xyz,0.)).xyz); let o=i*12u;
  dst[o]=bitcast<u32>(a.x);dst[o+1u]=bitcast<u32>(a.y);dst[o+2u]=bitcast<u32>(a.z); dst[o+3u]=pack2x16snorm(octE(N)); dst[o+4u]=pack2x16snorm(octE(Ta)); dst[o+5u]=src[p.uv+i*2u]; dst[o+6u]=src[p.uv+i*2u+1u]; dst[o+7u]=bitcast<u32>(b.x);dst[o+8u]=bitcast<u32>(b.y);dst[o+9u]=bitcast<u32>(b.z); dst[o+10u]=bitcast<u32>(T.w); }
`;
export const body =
  common +
  probes +
  /* wgsl */ `
struct BM { color:vec4f, a:vec4f }; // rgb metal | rough (<0: from orm), type, cutoff, hasNormal
@group(2) @binding(0) var<uniform> B:BM; @group(2) @binding(1) var tA:texture_2d<f32>; @group(2) @binding(2) var tN:texture_2d<f32>; @group(2) @binding(3) var tO:texture_2d<f32>; @group(2) @binding(4) var sm:sampler;
struct V { @builtin(position) p:vec4f, @location(0) w:vec3f, @location(1) n:vec3f, @location(2) t:vec4f, @location(3) uv:vec2f, @location(4) c:vec4f, @location(5) pc:vec4f };
@vertex fn vs(@location(0) pos:vec3f,@location(1) nrm:vec2f,@location(2) tan:vec2f,@location(3) uv:vec2f,@location(4) prev:vec3f,@location(5) tw:f32)->V{ var o:V; o.w=pos; o.n=octD(nrm); o.t=vec4f(octD(tan),tw); o.uv=vec2f(uv.x,1.-uv.y); o.p=F.vp*vec4f(pos,1.); if(B.a.y==1.){ o.p.z*=o.p.w/(o.p.w+.003); } o.c=F.vpNJ*vec4f(pos,1.); o.pc=F.prevVP*vec4f(prev,1.); return o; }
struct G { @location(0) a:vec4f, @location(1) n:vec4f, @location(2) l:vec4f, @location(3) v:vec2f };
@fragment fn fs(i:V,@builtin(front_facing) ff:bool)->G{ var N=normalize(i.n); if(!ff){ N=-N; } let A=textureSample(tA,sm,i.uv); let O=textureSample(tO,sm,i.uv); var tn=textureSample(tN,sm,i.uv).xy*2.-1.; if(B.a.y==5.){ tn*=1.22; } if(B.a.z>0.&&A.a<B.a.z){ discard; }
  var ao=1.; var r=B.a.x; if(r<0.){ r=O.g; ao=O.r; if(B.a.y==5.){ r*=.86; ao=mix(1.,ao,.62); } } if(B.a.w>0.){ let T=normalize(i.t.xyz-N*dot(N,i.t.xyz)); let Bi=cross(N,T)*i.t.w; N=normalize(T*tn.x+Bi*tn.y+N*sqrt(max(1.-dot(tn,tn),.05))); }
  let dn=fwidth(N); r=sqrt(clamp(r*r+min(dot(dn,dn)*.3,.15),.0009,1.)); let irr=shE(probeSH(i.w),N); var g:G; var al=A.rgb*B.color.rgb; if(B.a.y==5.){ al=pow(max(al,vec3f(0.)),vec3f(1.12,1.15,1.14))*.88; } /* summer tan */ g.a=vec4f(sqrt(clamp(al,vec3f(0.),vec3f(1.))),(B.a.y+.5)/16.); g.n=vec4f(octE(N),r,B.color.w); g.l=vec4f(irr*ao,ao); g.v=(i.c.xy/i.c.w-i.pc.xy/i.pc.w)*vec2f(.5,-.5); return g; }
`;
export const shadow =
  common +
  /* wgsl */ `
@group(1) @binding(0) var<storage,read> mats:array<Mat>; @group(1) @binding(1) var<storage,read> draws:array<Draw>; @group(1) @binding(2) var sm:sampler; @group(1) @binding(5) var tA1:texture_2d_array<f32>;
override C:i32=0;
fn S(p:vec3f)->vec4f{ if(C==0){ return F.sh0*vec4f(p,1.); } return F.sh1*vec4f(p,1.); }
struct V { @builtin(position) p:vec4f, @location(0) uv:vec2f, @location(1) @interpolate(flat) di:u32 };
@vertex fn vs(@location(0) pos:vec3f,@location(2) uv:vec2f,@location(5) wind:vec4f,@builtin(instance_index) ii:u32)->V{ var o:V; let D=draws[ii]; var p=pos; if(D.i.y==-1.){ p=sway(pos,wind,F.wind,false); } o.p=S((D.m*vec4f(p,1.)).xyz); o.uv=uv; o.di=ii; return o; }
@fragment fn fsA(i:V){ let M=mats[u32(draws[i.di].i.x)]; if(M.b.y>0.){ if(textureSampleLevel(tA1,sm,vec2f(i.uv.x,-i.uv.y)*M.a.y,i32(M.a.z),0.).a<.42){ discard; } } }
@vertex fn vsP(@location(0) pos:vec3f)->@builtin(position) vec4f{ return S(pos); }
@fragment fn fsCurtain(@builtin(position) p:vec4f){ if((u32(p.x)+u32(p.y))%2u==0u){ discard; } }
`;
export const fsq = /* wgsl */ `
@vertex fn vs(@builtin(vertex_index) i:u32)->@builtin(position) vec4f{ return vec4f(vec2f(f32((i<<1u)&2u),f32(i&2u))*2.-1.,0.,1.); }
`;
// lighting functions shared by the deferred pass and the forward transparents
export const lighting = /* wgsl */ `
@group(1) @binding(0) var sd0:texture_depth_2d; @group(1) @binding(1) var sd1:texture_depth_2d; @group(1) @binding(2) var smp:sampler_comparison; @group(1) @binding(3) var sl:sampler;
@group(1) @binding(4) var skyT:texture_2d<f32>; @group(1) @binding(5) var r0:texture_2d<f32>; @group(1) @binding(6) var r1:texture_2d<f32>; @group(1) @binding(7) var r2:texture_2d<f32>; @group(1) @binding(8) var r3:texture_2d<f32>;
fn vog(i:i32,n:i32,ph:f32)->vec2f{ let r=sqrt((f32(i)+.5)/f32(n)); let a=f32(i)*2.39996+ph; return vec2f(cos(a),sin(a))*r; }
fn sunVis(p:vec3f,n:vec3f,noise:f32)->f32{ let nl=dot(n,F.sunDir.xyz); let ph=noise*6.2832; let a0=(F.sh0*vec4f(p,1.)).xyz; let near=max(abs(a0.x),abs(a0.y))<.94;
  let hf=select(F.shInfo.y,F.shInfo.x,near); let rng=select(F.shInfo.w,F.shInfo.z,near); let N=f32(select(textureDimensions(sd1).x,textureDimensions(sd0).x,near)); let tx=2.*hf/N;
  let q=p+n*(tx*1.6+.0008)*(1.+2.*(1.-clamp(nl,0.,1.))); let c=select((F.sh1*vec4f(q,1.)).xyz,(F.sh0*vec4f(q,1.)).xyz,near); if(max(abs(c.x),abs(c.y))>.995){ return 1.; }
  let uv=c.xy*vec2f(.5,-.5)+.5; let bias=.0012/rng; var bd=0.; var bc=0.; let sr=min(.075,.0052*8.)/(2.*hf);
  for(var i=0;i<10;i++){ let t=vec2i((uv+vog(i,10,ph)*sr)*N); let d=select(textureLoad(sd1,t,0),textureLoad(sd0,t,0),near); if(d>c.z+bias){ bd+=d; bc+=1.; } }
  if(bc==0.){ return 1.; } let dist=max((bd/bc-c.z)*rng,0.); let rad=clamp(dist*F.sunDir.w,tx*1.2,.12)/(2.*hf); var s=0.;
  for(var i=0;i<14;i++){ let u=uv+vog(i,14,ph+1.3)*rad; s+=select(textureSampleCompareLevel(sd1,smp,u,c.z+bias),textureSampleCompareLevel(sd0,smp,u,c.z+bias),near); } return s/14.; }
fn boxp(p:vec3f,d:vec3f,c:vec3f,lo:vec3f,hi:vec3f)->vec3f{ let t=max((hi-p)/d,(lo-p)/d); let k=min(min(t.x,t.y),t.z); return p+d*max(k,.01)-c; }
fn refl(p:vec3f,d:vec3f,rough:f32)->vec3f{ let l0=clamp(rough,0.,1.)*5.; 
  if(p.z>-.12){ let lo=vec3f(-5.5,0.,-.05); let hi=vec3f(5.5,2.9,7.); let q=clamp(p,lo+.01,hi-.01); let c0=vec3f(-1.2,1.35,3.2); let c1=vec3f(3.2,1.5,3.); let w=smoothstep(.2,1.8,p.x);
    var a=vec3f(0.); if(w<1.){ a+=(1.-w)*textureSampleLevel(r0,sl,eq(normalize(boxp(q,d,c0,lo,hi))),l0).rgb; } if(w>0.){ a+=w*textureSampleLevel(r1,sl,eq(normalize(boxp(q,d,c1,lo,hi))),l0).rgb; } return a; }
  let lo=vec3f(-7.,-.04,-10.25); let hi=vec3f(7.,40.,-.25); let q=clamp(p,lo+.01,hi-.01); let tg=(q.y+.04)/max(-d.y,1e-4); let g=q+d*tg; let l=l0+select(0.,2.2,d.y<0.&&g.z>-9.3&&abs(g.x)<6.4); /* single fallen leaves smear when the panorama is stretched over the lawn */ let w=smoothstep(-2.8,-5.2,p.z); var a=vec3f(0.); if(w<1.){ a+=(1.-w)*textureSampleLevel(r2,sl,eq(normalize(boxp(q,d,vec3f(-.6,1.5,-1.9),lo,hi))),l).rgb; } if(w>0.){ a+=w*textureSampleLevel(r3,sl,eq(normalize(boxp(q,d,vec3f(.8,1.5,-6.2),lo,hi))),l).rgb; } return a; }
fn envB(F0:vec3f,r:f32,nv:f32)->vec3f{ let q=r*vec4f(-1.,-.0275,-.572,.022)+vec4f(1.,.0425,1.04,-.04); let a=min(q.x*q.x,exp2(-9.28*nv))*q.x+q.y; let ab=vec2f(-1.04,1.04)*a+q.zw; return F0*ab.x+ab.y; }
fn ggx(n:vec3f,v:vec3f,l:vec3f,r:f32,F0:vec3f)->vec3f{ let h=normalize(v+l); let nl=max(dot(n,l),0.); let nv=max(dot(n,v),1e-3); let nh=max(dot(n,h),0.); let a=max(r*r,.0016); let a2=a*a; let d=nh*nh*(a2-1.)+1.; let D=a2/(PI*d*d); let G=.5/(nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2)+1e-5); let f=pow(1.-max(dot(v,h),0.),5.); return min(D*G,4000.)*(F0+(1.-F0)*f)*nl; }
`;
export const shade =
  common +
  fsq +
  lighting +
  /* wgsl */ `
@group(2) @binding(0) var ga:texture_2d<f32>; @group(2) @binding(1) var gn:texture_2d<f32>; @group(2) @binding(2) var gl:texture_2d<f32>; @group(2) @binding(3) var gd:texture_depth_2d; @group(2) @binding(4) var hist:texture_2d<f32>;
fn wp(uv:vec2f,d:f32)->vec3f{ let h=F.invVP*vec4f(uv*vec2f(2.,-2.)+vec2f(-1.,1.),d,1.); return h.xyz/h.w; }
fn dz(d:f32)->f32{ return F.opt.w/max(d,1e-7); } // reversed infinite: view distance along -z
fn gtao(p:vec3f,n:vec3f,uv:vec2f,z:f32,noise:f32)->f32{ let R=.55; let pr=clamp(R*F.proj[1][1]*.5/z,.004,.22); var occ=0.; let asp=F.res.y/F.res.x;
  for(var s=0;s<2;s++){ let a=(f32(s)+noise)*PI*.5; let d=vec2f(cos(a)*asp,sin(a)); for(var g=-1;g<=1;g+=2){ var hm=0.; for(var k=1;k<=4;k++){ let t=(f32(k)-1.+fract(noise*7.3+.31*f32(k)))/4.; let u=uv+d*f32(g)*pr*(t*t+.012); if(any(u<vec2f(0.))||any(u>vec2f(1.))){ continue; } let sd0=textureLoad(gd,vec2i(u*F.res.xy),0); if(sd0<=0.){ continue; } let q=wp(u,sd0)-p; let l2=dot(q,q); let l=sqrt(l2); let c=max(dot(q,n)/max(l,1e-4)-.06,0.)*clamp(1.-l2/(R*R),0.,1.); hm=max(hm,c); } occ+=hm*hm*.5+hm*.5; } }
  return clamp(1.-occ*.25*1.55,0.,1.); }
fn contact(p:vec3f,n:vec3f,z:f32,noise:f32)->f32{ let L=min(.02+.012*z,.09); for(var k=0;k<8;k++){ let q=p+n*.0015*z+F.sunDir.xyz*L*(f32(k)+noise)/8.; let c=F.vp*vec4f(q,1.); let u=c.xy/c.w*vec2f(.5,-.5)+.5; if(any(u<vec2f(0.))||any(u>vec2f(1.))){ return 1.; } let sz=dz(textureLoad(gd,vec2i(u*F.res.xy),0)); let d=c.w-sz; if(d>.0015*z+.001&&d<.05){ return 0.; } } return 1.; }
fn ssr(p:vec3f,d:vec3f,z:f32,rough:f32,noise:f32)->vec4f{ var t=.03+.01*z; let g=1.24; var last=0.; for(var k=0;k<26;k++){ let q=p+d*t*(1.+(noise-.5)*.2); let c=F.vp*vec4f(q,1.); if(c.w<.05){ return vec4f(0.); } let u=c.xy/c.w*vec2f(.5,-.5)+.5; if(any(u<vec2f(.002))||any(u>vec2f(.998))){ return vec4f(0.); } let sz=dz(textureLoad(gd,vec2i(u*F.res.xy),0)); let e=c.w-sz; if(e>.004*z&&e<t*.35+.03){
      var lo=last; var hi=t; for(var b=0;b<5;b++){ let m=(lo+hi)*.5; let cc=F.vp*vec4f(p+d*m,1.); let uu=cc.xy/cc.w*vec2f(.5,-.5)+.5; if(cc.w-dz(textureLoad(gd,vec2i(uu*F.res.xy),0))>.002*z){ hi=m; } else { lo=m; } }
      let hp=p+d*hi; let pc=F.prevVP*vec4f(hp,1.); let pu=pc.xy/pc.w*vec2f(.5,-.5)+.5; let ed=min(min(pu.x,1.-pu.x),min(pu.y,1.-pu.y)); if(ed<0.){ return vec4f(0.); } return vec4f(min(textureSampleLevel(hist,sl,pu,0.).rgb,vec3f(60.)),smoothstep(0.,.07,ed)); } last=t; t=t*g+.012; if(t>9.){ break; } } return vec4f(0.); }
@fragment fn fs(@builtin(position) fp:vec4f)->@location(0) vec4f{ let px=vec2i(fp.xy); let uv=fp.xy*F.res.zw; let d=textureLoad(gd,px,0);
  if(d<=0.){ let dir=normalize(wp(uv,1e-4)-F.cam.xyz); var s=textureSampleLevel(skyT,sl,eq(dir),0.).rgb; let c=dot(dir,F.sunDir.xyz); s+=F.sunE.rgb*(smoothstep(.99998,.999992,c)*2200.+.05*pow(max(c,0.),900.)); return vec4f(s,1.); }
  let A=textureLoad(ga,px,0); let G=textureLoad(gn,px,0); let L=textureLoad(gl,px,0); let alb=A.rgb*A.rgb; let ty=i32(floor(A.a*16.)); let N=octD(G.xy); let r=G.z; let m=G.w; let P=wp(uv,d); let z=dz(d); let V=normalize(F.cam.xyz-P);
  let n1=ign(fp.xy,F.misc.y); let n2=ign(fp.yx+37.,F.misc.y); let sd=F.sunDir.xyz; let nl=dot(N,sd); let nv=max(dot(N,V),.02);
  let F0=mix(vec3f(.04),alb,m); let kd=alb*(1.-m); var o=vec3f(0.); let ao=mix(1.,gtao(P,N,uv,z,n1),select(1.,.55,L.a<0.)); let la=abs(L.a); // baked light already holds static occlusion

  let leaf=ty==2||ty==3; var vis=0.; if(nl>-.35||leaf||ty==5){ vis=sunVis(P+sd*select(0.,.005,ty==2),select(N,N*sign(nl+1e-5),leaf),n2); if(vis>0.&&!leaf){ vis*=contact(P,N,z,n1); } }
  var E=F.sunE.rgb*vis; if(ty==3){ let f=clamp((la-.32)/.68,0.,1.); E*=mix(.25,1.15,f); } // low sun is blocked by neighbouring blades towards the soil
  if(leaf){ let t=select(vec3f(1.5,1.7,.55)*.30,vec3f(1.5,1.7,.55)*.40,ty==3); o+=E*kd/PI*(max(nl,0.)*.72+max(-nl,0.)*t*1.0); }
  else if(ty==5){ let w=vec3f(.17,.06,.04); let dl=max((vec3f(nl)+w)/((1.+w)*(1.+w)),vec3f(0.)); o+=E*kd/PI*dl; }  // skin: red light bleeds past the terminator
  else if(ty==1||ty==4){ let f=pow(1.-nv,3.)*.22; o+=E*(kd*(1.+f)/PI)*(max(nl,0.)*.94+.06*max(nl+.3,0.)); if(ty==4){ o+=E*kd*.16/PI*max(-nl,0.); } }
  else { o+=E*kd/PI*max(nl,0.); }
  // turf normals lean upwards for stable diffuse light, so they would act as one mirror; real blades point everywhere and hide each other's gloss
  let gl=select(1.,.10,ty==3); if(nl>0.){ o+=E*ggx(N,V,sd,max(r,.045),F0)*gl; }
  let j=ao/(1.-alb*.72*(1.-ao)); o+=kd/PI*L.rgb*j; if(leaf){ o+=kd*vec3f(.35,.42,.12)*L.rgb/PI*ao; }
  let R=reflect(-V,N); let eb=envB(F0,r,nv); let so=clamp(pow(nv+ao,exp2(-16.*r-1.))-1.+ao,0.,1.)*mix(1.,la,.8); var sp=refl(P,normalize(mix(R,N,r*r*.6)),r); 
  // the static probe cannot know local light: scale rough reflections by the ratio of local to probe light
  if(P.z>0.||leaf){ let lp=dot(L.rgb,vec3f(.33))/PI; let k=smoothstep(.25,.75,r); let pr=max(dot(refl(P,N,1.),vec3f(.33)),1e-3); sp*=mix(1.,clamp(lp/pr,.15,2.),k); }
  if(r<.5&&!leaf){ let jit=(vec3f(n1,n2,fract(n1+n2*1.6))-.5)*r*r*.7; let h=ssr(P+N*.003*z,normalize(R+jit),z,r,n2); sp=mix(sp,h.rgb,h.a*(1.-smoothstep(.34,.5,r))); }
  o+=sp*eb*so*select(1.,.35,ty==3); return vec4f(min(o,vec3f(3e4)),1.); }
`;
// The captured room. Gaussian splats trained on path-traced views hold the light of everything that stays still; the engine holds
// detail finer than a splat and everything that moves. Each static pixel keeps its own detail and takes its broad colour and light
// from the splats: pixel * blur(splats) / blur(engine), both blurs over the same surface.
export const capture =
  common +
  fsq +
  /* wgsl */ `
@group(1) @binding(0) var ei:texture_2d<f32>; @group(1) @binding(1) var sp:texture_2d<f32>; @group(1) @binding(2) var gn:texture_2d<f32>; @group(1) @binding(3) var gl:texture_2d<f32>; @group(1) @binding(4) var gd:texture_depth_2d; @group(1) @binding(5) var<uniform> cw:vec4f;
fn wp(uv:vec2f,d:f32)->vec3f{ let h=F.invVP*vec4f(uv*vec2f(2.,-2.)+vec2f(-1.,1.),d,1.); return h.xyz/h.w; }
// shade cast by moving things only (the visitor, the door, the mug); the capture already holds the room's own
fn moving(p:vec3f,n:vec3f,uv:vec2f,z:f32,noise:f32)->f32{ let R=.60; let pr=clamp(R*F.proj[1][1]*.5/z,.004,.30); var occ=0.; let asp=F.res.y/F.res.x;
  for(var s=0;s<3;s++){ let a=(f32(s)+noise)*PI/3.; let d=vec2f(cos(a)*asp,sin(a)); for(var g=-1;g<=1;g+=2){ var hm=0.; for(var k=1;k<=6;k++){ let t=(f32(k)-1.+fract(noise*7.3+.31*f32(k)))/6.; let u=uv+d*f32(g)*pr*(t*t+.010); if(any(u<vec2f(0.))||any(u>vec2f(1.))){ continue; } let q0=vec2i(u*F.res.xy); if(textureLoad(gl,q0,0).a<0.){ continue; } let e=textureLoad(gd,q0,0); if(e<=0.){ continue; } let q=wp(u,e)-p; let l2=dot(q,q); let l=sqrt(l2); hm=max(hm,max(dot(q,n)/max(l,1e-4)-.05,0.)*clamp(1.-l2/(R*R),0.,1.)); } occ+=hm*hm*.5+hm*.5; } }
  return clamp(1.-occ/6.*1.35,.12,1.); }
@fragment fn fs(@builtin(position) fp:vec4f)->@location(0) vec4f{ let px=vec2i(fp.xy); let c=textureLoad(ei,px,0); let d=textureLoad(gd,px,0); if(d<=0.||textureLoad(gl,px,0).a>=0.){ return c; }
  let P=wp(fp.xy*F.res.zw,d); let N=octD(textureLoad(gn,px,0).xy); if(P.z<select(.02,-.006,N.z>.6)||cw.x<=0.){ return c; } /* the window wall's inner face lies at z = 0 */ let z=F.opt.w/d;
  // places where the capture cannot be right: moving sunlight, round the mug's first place, and round the visitor's feet and seat
  var k=cw.x*smoothstep(.75,1.9,z); /* close up the splats are softer than the engine and bleed over edges */ let nl=dot(N,F.sunDir.xyz); let t=(-.16-P.z)/F.sunDir.z; let h=P+F.sunDir.xyz*t; let e=min(min(h.x+3.0,3.0-h.x),min(h.y,2.72-h.y)); k*=1.-smoothstep(-.10,.06,e)*smoothstep(0.,.05,nl);
  if(N.y<-.7&&P.y>2.4){ return c; } /* few training views look up: the ceiling keeps its own light */ k*=smoothstep(.10,.22,distance(P,vec3f(-.62,.40,3.12))); k*=smoothstep(.07,.13,distance(P,vec3f(-3.5,1.38,6.99))); /* the thermostat is smaller than the blur */ for(var i=0;i<2;i++){ k*=mix(1.,smoothstep(.12,.45,distance(P,F.feet[i].xyz)),F.feet[i].w); k*=mix(1.,smoothstep(.10,.50,distance(P,F.cush[i+1].xyz)),smoothstep(0.,.02,F.cush[i+1].w)); } if(k<=.003){ return c; }
  let R=F.res.y*.0105; let ph=ign(fp.xy,F.misc.y)*6.2832; var a=vec3f(0.); var b=vec3f(0.); var w=0.;
  for(var i=0;i<20;i++){ let r=sqrt((f32(i)+.5)/20.)*R; let q=px+vec2i(round(r*vec2f(cos(f32(i)*2.39996+ph),sin(f32(i)*2.39996+ph)))); if(any(q<vec2i(0))||any(q>=vec2i(F.res.xy))){ continue; } let dq=textureLoad(gd,q,0); if(dq<=0.||textureLoad(gl,q,0).a>=0.){ continue; }
    let S=textureLoad(sp,q,0); if(S.a<.6){ continue; } let off=abs(dot(wp((vec2f(q)+.5)*F.res.zw,dq)-P,N)); let u=exp(-off/(.006*z+.004))*pow(max(dot(octD(textureLoad(gn,q,0).xy),N),0.),3.); a+=S.rgb/S.a*u; b+=min(textureLoad(ei,q,0).rgb,vec3f(8.))*u; w+=u; }
  if(w<1.5){ return c; } let g=clamp((a+.0005*w)/(b+.0005*w),vec3f(.35),vec3f(2.6)); return vec4f(c.rgb*mix(vec3f(1.),g*moving(P,N,fp.xy*F.res.zw,z,ign(fp.xy,F.misc.y)),k),c.a); }
`;
export const forward =
  common +
  lighting +
  probes
    .replaceAll('@group(1) @binding(10)', '@group(2) @binding(0)')
    .replaceAll('@group(1) @binding(11)', '@group(2) @binding(1)') +
  /* wgsl */ `
struct O { @location(0) c:vec4f }; // rgb added, alpha = transmittance of what lies behind
@group(3) @binding(0) var tx:texture_2d<f32>;
// distant trees: radiance cards rendered offline from the garden, true depth and parallax
struct VD { @builtin(position) p:vec4f, @location(0) uv:vec2f };
@vertex fn vsD(@location(0) p:vec3f,@location(1) uv:vec2f)->VD{ return VD(F.vp*vec4f(p,1.),uv); }
@fragment fn fsD(i:VD)->O{ let c=textureSampleLevel(tx,sl,i.uv,0.); return O(vec4f(c.rgb*c.rgb*4.,1.-c.a)); }
struct VC { @builtin(position) p:vec4f, @location(0) w:vec3f, @location(1) n:vec3f, @location(2) uv:vec2f };
@vertex fn vsC(@location(0) p:vec3f,@location(1) n:vec3f,@location(2) uv:vec2f)->VC{ return VC(F.vp*vec4f(p,1.),p,n,uv); }
@fragment fn fsC(i:VC)->O{ var N=normalize(i.n); let V=normalize(F.cam.xyz-i.w); if(dot(N,V)<0.){ N=-N; } let nv=max(dot(N,V),.06); let nl=dot(N,F.sunDir.xyz); let vis=sunVis(i.w+F.sunDir.xyz*.04,N*sign(nl+1e-4),ign(i.p.xy,F.misc.y));
  let wv=.5+.25*sin(i.uv.x*5200.)+.25*sin(i.uv.y*5200.); let fw=fwidth(i.uv.x*5200.); let hem=1.-step(.012,min(i.uv.x,1.2-i.uv.x))*step(.10,2.65-i.uv.y)*step(.075,i.uv.y); let cov=clamp((.40+.18*(wv-.5)*exp(-fw))/pow(nv,.62)+hem*.3,0.,.97); let alb=vec3f(.80,.77,.70);
  let S=probeSH(i.w); let E=F.sunE.rgb*vis; let front=max(nl,0.); let back=max(-nl,0.); let c=alb/PI*(E*(front*.55+back*.40)+shE(S,N)*.55+shE(S,-N)*.42); return O(vec4f(c*cov,1.-cov)); }
struct VG { @builtin(position) p:vec4f, @location(0) w:vec3f, @location(1) n:vec3f, @location(2) l:vec3f };
struct Draw2 { m:mat4x4f, pm:mat4x4f, i:vec4f }; 
@group(2) @binding(2) var<storage,read> draws:array<Draw2>; @group(2) @binding(3) var mir:texture_2d<f32>;
@vertex fn vsG(@location(0) p:vec3f,@location(1) n:vec2f,@builtin(instance_index) ii:u32)->VG{ let M=draws[ii].m; let w=M*vec4f(p,1.); return VG(F.vp*w,w.xyz,(M*vec4f(octD(n),0.)).xyz,p); }
@fragment fn fsG(i:VG,@builtin(front_facing) ff:bool)->O{ let N=normalize(i.n); let V=normalize(F.cam.xyz-i.w); let c=dot(N,V); if(c<=0.||abs(N.z)<.5){ return O(vec4f(0.,0.,0.,1.)); }
  let g=sqrt(max(1.-(1.-c*c)/2.31,0.)); let rs=(c-1.52*g)/(c+1.52*g); let rp=(1.52*c-g)/(1.52*c+g); let f1=.5*(rs*rs+rp*rp); let f=2.*f1/(1.+f1); // two surfaces
  // 24 mm pane is never perfectly flat; faint hand marks near the pull
  let wob=(vn(i.l*vec3f(1.3,1.1,1.))-.5)*.0035; let R=reflect(-V,normalize(N+vec3f(wob,wob*.7,0.))); var r=refl(vec3f(i.w.xy,select(-.3,-.04,R.z>0.)),R,.0); /* each face mirrors its own side of the glazing */ let m=textureSampleLevel(mir,sl,vec2f(i.p.x*F.res.z,i.p.y*F.res.w),0.); r=mix(r,m.rgb,m.a);
  var smg=0.; let d=(i.l.xy-vec2f(select(.35,-2.72,i.l.x<0.),1.12))/vec2f(.22,.30); let q=vn(i.l*vec3f(60.,46.,1.)); smg=smoothstep(.62,.9,q)*exp(-dot(d,d))*.7+.10*vn(i.l*vec3f(4.,3.,1.)); let vis=sunVis(i.w,F.sunDir.xyz,.3); let E=F.sunE.rgb*vis; let hz=pow(max(dot(-V,F.sunDir.xyz),0.),6.); let sc=E*smg*(.0035+.02*hz)+E*ggx(N,V,F.sunDir.xyz,.045,vec3f(.04));
  let T=(1.-f)*.93*(1.-smg*.03); return O(vec4f(r*f+sc,T)); }
// watch crystal
struct VB { @builtin(position) p:vec4f, @location(0) w:vec3f, @location(1) n:vec3f };
@vertex fn vsW(@location(0) p:vec3f,@location(1) n:vec2f)->VB{ return VB(F.vp*vec4f(p,1.),p,octD(n)); }
@fragment fn fsW(i:VB)->O{ let V=normalize(F.cam.xyz-i.w); let N=normalize(i.n); let c=max(dot(N,V),0.); let f=.018+.98*pow(1.-c,5.); let v=sunVis(i.w,N,.5); return O(vec4f(refl(i.w,reflect(-V,N),.02)*f+F.sunE.rgb*v*ggx(N,V,F.sunDir.xyz,.045,vec3f(.025)),1.-f)); }
// player mirrored in the door glass
struct VM { @builtin(position) p:vec4f, @location(0) w:vec3f, @location(1) n:vec3f, @location(2) uv:vec2f, @location(3) s:f32 };
struct BM { color:vec4f, a:vec4f }; @group(3) @binding(1) var<uniform> B:BM; @group(3) @binding(2) var tA:texture_2d<f32>; @group(3) @binding(3) var sm:sampler;
@vertex fn vsM(@location(0) p:vec3f,@location(1) n:vec2f,@location(3) uv:vec2f)->VM{ let zp=F.gi.y; let q=vec3f(p.x,p.y,2.*zp-p.z); return VM(F.vp*vec4f(q,1.),p,octD(n),vec2f(uv.x,1.-uv.y),(p.z-zp)*sign(F.cam.z-zp)); }
@fragment fn fsM(i:VM)->@location(0) vec4f{ let a=textureSampleLevel(tA,sm,i.uv,2.); if(i.s<0.||(B.a.z>0.&&a.a<B.a.z)){ discard; } let N=normalize(i.n); let k=a.rgb*B.color.rgb; let e=shE(probeSH(i.w),N)+F.sunE.rgb*max(dot(N,F.sunDir.xyz),0.)*sunVis(i.w,N,.4); return vec4f(k*e/PI*(1.-.5*B.color.w),1.); }
`;
export const post =
  common +
  fsq +
  /* wgsl */ `
@group(1) @binding(0) var cur:texture_2d<f32>; @group(1) @binding(1) var his:texture_2d<f32>; @group(1) @binding(2) var vel:texture_2d<f32>; @group(1) @binding(3) var dep:texture_depth_2d; @group(1) @binding(4) var sl:sampler;
fn yc(c:vec3f)->vec3f{ return vec3f(dot(c,vec3f(.25,.5,.25)),dot(c,vec3f(.5,0.,-.5)),dot(c,vec3f(-.25,.5,-.25))); } fn cy(c:vec3f)->vec3f{ let t=c.x-c.z; return vec3f(t+c.y,c.x+c.z,t-c.y); }
fn tm(c:vec3f)->vec3f{ return c/(1.+F.opt.x*max(c.r,max(c.g,c.b))); } fn it(c:vec3f)->vec3f{ return c/max(1.-F.opt.x*max(c.r,max(c.g,c.b)),1e-3); }
fn bic(uv:vec2f)->vec3f{ let s=F.res.xy; let p=uv*s; let c=floor(p-.5)+.5; let f=p-c; let w0=f*(-.5+f*(1.-.5*f)); let w1=1.+f*f*(-2.5+1.5*f); let w2=f*(.5+f*(2.-1.5*f)); let w3=f*f*(-.5+.5*f); let w12=w1+w2; let a=(c-1.)/s; let b=(c+2.)/s; let m=(c+w2/w12)/s;
  var r=textureSampleLevel(his,sl,vec2f(m.x,a.y),0.).rgb*w12.x*w0.y+textureSampleLevel(his,sl,vec2f(a.x,m.y),0.).rgb*w0.x*w12.y+textureSampleLevel(his,sl,m,0.).rgb*w12.x*w12.y+textureSampleLevel(his,sl,vec2f(b.x,m.y),0.).rgb*w3.x*w12.y+textureSampleLevel(his,sl,vec2f(m.x,b.y),0.).rgb*w12.x*w3.y; let k=w12.x*w0.y+w0.x*w12.y+w12.x*w12.y+w3.x*w12.y+w12.x*w3.y; return max(r/k,vec3f(0.)); }
@fragment fn taa(@builtin(position) fp:vec4f)->@location(0) vec4f{ let px=vec2i(fp.xy); let hi=vec2i(F.res.xy)-1; var m1=vec3f(0.); var m2=vec3f(0.); var bd=0.; var bp=px; var c=vec3f(0.); var ws=0.; let jit=F.gi.zw;
  for(var y=-1;y<=1;y++){ for(var x=-1;x<=1;x++){ let q=clamp(px+vec2i(x,y),vec2i(0),hi); let s=tm(textureLoad(cur,q,0).rgb); let k=yc(s); m1+=k; m2+=k*k; let d=textureLoad(dep,q,0); if(d>bd){ bd=d; bp=q; } let o=vec2f(f32(x),f32(y))-jit; let w=exp(-2.3*dot(o,o)); c+=s*w; ws+=w; } }
  c/=ws; if(F.misc.z>0.||F.opt.z<0.){ return vec4f(it(c),1.); } m1/=9.; let sg=sqrt(max(m2/9.-m1*m1,vec3f(0.))); var v=textureLoad(vel,bp,0).xy; if(bd<=0.){ let uv0=fp.xy*F.res.zw; let h=F.invVP*vec4f(uv0*vec2f(2.,-2.)+vec2f(-1.,1.),1e-6,1.); let q=F.prevVP*vec4f(h.xyz/h.w,1.); v=uv0-(q.xy/q.w*vec2f(.5,-.5)+.5)-jit*F.res.zw*0.; }
  let u=fp.xy*F.res.zw-v; if(any(u<vec2f(0.))||any(u>vec2f(1.))){ return vec4f(it(c),1.); } let hh=yc(tm(bic(u))); let e=sg*1.35+1e-4; let q=hh-m1; let a=abs(q/e); let ma=max(a.x,max(a.y,a.z)); let cl=select(hh,m1+q/ma,ma>1.); let sp=length(v*F.res.xy); let al=clamp(.055+.02*sp*.2+.08*smoothstep(1.,4.,ma),.05,.35); return vec4f(it(mix(cy(cl),c,al)),1.); }
`;
export const expo =
  common +
  /* wgsl */ `
@group(1) @binding(0) var cur:texture_2d<f32>; @group(1) @binding(1) var<storage,read_write> ex:array<f32>;
@compute @workgroup_size(1) fn main(){ let s=vec2f(textureDimensions(cur)); var a=0.; var w=0.; var wb=vec3f(0.); for(var y=0;y<27;y++){ for(var x=0;x<48;x++){ let u=(vec2f(f32(x),f32(y))+.5)/vec2f(48.,27.); let c=textureLoad(cur,vec2i(u*s),0).rgb; let l=clamp(log2(dot(c,vec3f(.2126,.7152,.0722))+1e-4),-7.,7.); let d=(u-.5)*vec2f(1.6,1.9); let k=exp(-dot(d,d)*1.6)*(1.+.12*max(l,0.)); a+=l*k; w+=k; let g=max(c.r,max(c.g,c.b)); let q=min(c.r,min(c.g,c.b)); wb+=c/(g+1e-4)*k*smoothstep(.25,.6,q/(g+1e-4))*smoothstep(-6.,-2.,l); } }
  let t=a/w; // the eye adapts most of the way, never fully: outdoors stays brighter, the room stays dimmer
  let ev=-t*.80-1.48-.95*smoothstep(-1.8,.8,t); /* in full sun protect skin and pale walls */ if(F.opt.z<0.||ex[1]==0.){ ex[0]=ev; ex[1]=1.; } else { let dt=F.opt.z; let k=select(1.-exp(-dt*.85),1.-exp(-dt*2.4),ev<ex[0]); ex[0]+=(ev-ex[0])*k; } ex[2]=exp2(ex[0]+F.opt.y);
  // chromatic adaptation: vision and cameras discount most of the tint of the light, not all of it
  let m=wb+vec3f(.02*w); var gn2=pow(vec3f(m.g)/m,vec3f(.50)); gn2=clamp(gn2/dot(gn2,vec3f(.2126,.7152,.0722)),vec3f(.6),vec3f(1.8)); let kk=select(1.-exp(-F.opt.z*.7),1.,F.opt.z<0.); for(var i=0;i<3;i++){ ex[4+i]=mix(ex[4+i],gn2[i],kk); } }
`;
export const down =
  fsq +
  /* wgsl */ `
@group(0) @binding(0) var t:texture_2d<f32>; @group(0) @binding(1) var s:sampler;
@fragment fn dn(@builtin(position) p:vec4f)->@location(0) vec4f{ let z=1./vec2f(textureDimensions(t)); let u=p.xy*2.*z; var c=textureSampleLevel(t,s,u,0.)*4.; for(var i=0;i<4;i++){ c+=textureSampleLevel(t,s,u+vec2f(f32(i&1)*2.-1.,f32(i>>1)*2.-1.)*z*1.5,0.); } return min(c/8.,vec4f(4000.)); }
@fragment fn up(@builtin(position) p:vec4f)->@location(0) vec4f{ let z=1./vec2f(textureDimensions(t)); let u=p.xy*.5*z; var c=textureSampleLevel(t,s,u,0.)*4.; for(var i=0;i<4;i++){ c+=textureSampleLevel(t,s,u+vec2f(f32(i&1)*2.-1.,f32(i>>1)*2.-1.)*z,0.)*2.; c+=textureSampleLevel(t,s,u+select(vec2f(0.,f32(i)*2.-5.),vec2f(f32(i)*2.-1.,0.),i<2)*z*1.5,0.); } return c/16.; }
@fragment fn mip(@builtin(position) p:vec4f)->@location(0) vec4f{ return textureSampleLevel(t,s,p.xy/(vec2f(textureDimensions(t))*.5),0.); }
`;
export const final =
  common +
  fsq +
  /* wgsl */ `
@group(1) @binding(0) var hdr:texture_2d<f32>; @group(1) @binding(1) var bl:texture_2d<f32>; @group(1) @binding(2) var sl:sampler; @group(1) @binding(3) var<storage,read> ex:array<f32>; @group(1) @binding(4) var dep:texture_depth_2d; @group(1) @binding(5) var vel:texture_2d<f32>;
fn agx(c0:vec3f)->vec3f{ let M=mat3x3f(.842479062253094,.0423282422610123,.0423756549057051,.0784335999999992,.878468636469772,.0784336,.0792237451477643,.0791661274605434,.879142973793104); var v=M*max(c0,vec3f(1e-10)); v=(log2(v)+12.47393)/16.5; v=clamp((v-.606)*1.17+.606,vec3f(0.),vec3f(1.)); let a=v*v; let b=a*a; v=15.5*b*a-40.14*b*v+31.96*b-6.868*a*v+.4298*a+.1191*v-.00232;
  let l=dot(v,vec3f(.2126,.7152,.0722)); v=pow(max(v,vec3f(0.)),vec3f(1.20))*1.03; v=l+(v-l)*1.10; let I=mat3x3f(1.19687900512017,-.0528968517574562,-.0529716355144438,-.0980208811401368,1.15190312990417,-.0980434501171241,-.0990297440797205,-.0989611768448433,1.15107367264116); return clamp(I*v,vec3f(0.),vec3f(1.)); } // display-encoded
@fragment fn fs(@builtin(position) fp:vec4f)->@location(0) vec4f{ let R=vec2f(textureDimensions(hdr)); let O=F.gi.x; let out=vec2f(F.misc.w,F.misc.w*F.res.y/F.res.x); let uv=fp.xy/out; var c=textureSampleLevel(hdr,sl,uv,0.).rgb; let cine=O>0.;
  let fd=max(F.sunE.w,.15); let ap=select(.0016*smoothstep(1.3,.8,fd),.0068,cine);
  if(cine){ let d=(uv-.5); let r2=dot(d,d); let k=d*r2*.0016; c.r=textureSampleLevel(hdr,sl,uv+k,0.).r; c.b=textureSampleLevel(hdr,sl,uv-k,0.).b; }
  if(ap>1e-5){ // the eye's 3 mm pupil also softens what lies behind something held close
    // thin-lens blur, 35 mm at T2.8 focused where the eye rests; gather with depth rejection
    let z=F.opt.w/max(textureLoad(dep,vec2i(uv*F.res.xy),0),1e-6); let coc=clamp(abs(1./fd-1./z)*ap*F.res.x*.5,0.,14.); let v=textureLoad(vel,vec2i(uv*F.res.xy),0).xy*.25*F.br[1].w*select(0.,1.,cine); var a=c; var w=1.; let n=ign(fp.xy,F.misc.y)*6.28; for(var i=0;i<18;i++){ let s=sqrt((f32(i)+.5)/18.); let an=f32(i)*2.4+n; let u=uv+vec2f(cos(an),sin(an))*s*coc/R+v*((f32(i)+.5)/18.-.5)*2.; let q=textureSampleLevel(hdr,sl,u,0.).rgb; let zz=F.opt.w/max(textureLoad(dep,vec2i(clamp(u,vec2f(0.),vec2f(.999))*F.res.xy),0),1e-6); let cc=clamp(abs(1./fd-1./zz)*ap*F.res.x*.5,0.,14.); let k2=select(1.,clamp(cc-s*coc+1.,0.,1.),zz<z-.1); a+=min(q,vec3f(80.))*k2; w+=k2; } c=a/w; }
  let b=textureSampleLevel(bl,sl,uv,0.).rgb; c=mix(c,b,select(.017,.040,cine)); let q=uv-.5; c*=1.-dot(q,q)*select(.16,.42,cine); c*=ex[2]*vec3f(ex[4],ex[5],ex[6]); let ld=F.br[0].w; if(ld>0.){ let y=abs(uv.y-.56)*2.; c*=1.-smoothstep(1.25-1.35*ld,1.6-1.35*ld,y); } { let lw=vec3f(.2126,.7152,.0722); let y=dot(c,lw); let k=.50; if(y>k){ var m=0.; for(var i=0;i<8;i++){ let an=f32(i)*.7854; m+=log(max(dot(textureSampleLevel(hdr,sl,uv+vec2f(cos(an),sin(an))*(2.+2.*f32(i&1))/R,0.).rgb,lw),1e-4)); } let e=ex[2]*dot(vec3f(ex[4],ex[5],ex[6]),lw); let d=clamp(y/max(exp(m/8.)*e,1e-4),.6,1.6); c*=pow(k/y,.44)*pow(d,.80*smoothstep(k,3.*k,y)); } } /* sensor-like shoulder: sunlit boards keep their grain */ var o=agx(c); let g=h13(vec3f(fp.xy,F.misc.y))+h13(vec3f(fp.yx+91.,F.misc.y+3.))-1.; let l=dot(o,vec3f(.33)); o+=g*(select(.0045,.014,cine)*(1.-.6*l)+.002); return vec4f(o,1.); }
`;
// Single-term outputs of the lighting pass, used for the rendering breakdown and for debugging.
export const shadeView = (k) => {
  const end = 'o+=sp*eb*so*select(1.,.35,ty==3); return vec4f(min(o,vec3f(3e4)),1.); }';
  if (!shade.includes(end)) throw Error('shade ending changed');
  const v = {
    albedo: 'alb*2.',
    normal: '(N*.5+.5)*2.',
    ao: 'vec3f(ao)*2.',
    indirect: 'L.rgb/PI',
    sun: 'E*max(nl,0.)/PI',
    specular: 'sp*eb*so',
    roughness: 'vec3f(r)*2.',
    type: 'vec3f(f32(ty&1),f32((ty>>1)&1),f32(ty>>2))',
    diffuse: 'o',
  }[k];
  if (!v) throw Error('unknown view ' + k);
  return shade.replace(end, `return vec4f(${v},1.); }`);
};
