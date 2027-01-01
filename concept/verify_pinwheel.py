# Pinwheel Toggle Stacker: kinematics, collision and dead-centre check. Units: d = 1. Edit h (half panel side) and rs (shaft radius + clearance) with real dimensions.
import numpy as np
# Units: d = 1 (old edge-midpoint pin distance). Panel side from photo = 1.13 d.
d=1.0; h=0.565; rs=0.06   # half panel side, shaft radius (incl. clearance)
A=np.array([1.0,1.0]); B=np.array([-1.0,-1.0])
s3=np.sqrt(3)
g=np.sqrt(2); a=(s3-1)/2; b=(s3+1)/2; c=(np.sqrt(6)-np.sqrt(2))/2
print(f"links: ground {g:.4f} crank {a:.4f} coupler {b:.4f} rocker {c:.4f}; b+a={b+a:.4f} b-a={b-a:.4f}")
print("Grashof s+l<=p+q:", a+g, "<=", b+c, a+g<=b+c)

# panels: name, pivot, open centre, rotation sign (+1 CCW), eccentric phase at open (deg), chord line angle
P=[("N",A,np.array([0,2.0]),+1,210,30),("E",A,np.array([2.0,0]),-1,240,60),
   ("S",B,np.array([0,-2.0]),+1,30,210),("W",B,np.array([-2.0,0]),-1,60,240)]
def rot(v,t): c_,s_=np.cos(t),np.sin(t); return np.array([c_*v[0]-s_*v[1],s_*v[0]+c_*v[1]])
def circ_int(p0,r0,p1,r1):
    dv=p1-p0; D=np.linalg.norm(dv); x=(r0**2-r1**2+D**2)/(2*D); y2=r0**2-x**2
    y=np.sqrt(max(y2,0)); u=dv/D; n=np.array([-u[1],u[0]])
    return [p0+u*x+n*y, p0+u*x-n*y]
TH=np.radians(np.linspace(0,180,1801))
res={}
for name,piv,oc,sg,ph,la in P:
    B2=np.array([np.cos(np.radians(la)),np.sin(np.radians(la))])*(b-a)  # open rocker pin (folded)
    prev=B2; r0ang=np.arctan2(*(B2-piv)[::-1]); angs=[];cpl=[]
    for t in TH:
        C=a*np.array([np.cos(np.radians(ph)+t),np.sin(np.radians(ph)+t)])
        sols=circ_int(piv,c,C,b); Bp=min(sols,key=lambda q:np.linalg.norm(q-prev)); prev=Bp
        ang=np.arctan2(*(Bp-piv)[::-1])-r0ang; ang=(ang+np.pi)%(2*np.pi)-np.pi
        angs.append(ang); cpl.append((C,Bp))
    angs=np.array(angs); res[name]=(angs,cpl)
    mono=np.all(np.diff(angs*sg)>=-1e-9)
    print(f"{name}: start {np.degrees(angs[0]):6.2f}  end {np.degrees(angs[-1]):7.2f}  monotonic {mono}")
# panel vs shafts (any timing): sample all panel angles 0..90
def panel_hits(name,piv,oc,sg,q):
    worst=9
    for t in np.radians(np.linspace(0,90,901))*sg:
        cen=piv+rot(oc-piv,t)
        v=rot(q-cen,-t); dx=max(abs(v[0])-h,0); dy=max(abs(v[1])-h,0); worst=min(worst,np.hypot(dx,dy))
    return worst
print("min gap panel edge -> shaft centre (needs > rs):")
for name,piv,oc,sg,ph,la in P:
    print(" ",name,"to A",round(panel_hits(name,piv,oc,sg,A),3),"to B",round(panel_hits(name,piv,oc,sg,B),3))
# end state check
for name,piv,oc,sg,ph,la in P:
    cen=piv+rot(oc-piv,np.radians(90)*sg); print(" ",name,"final centre",np.round(cen,6))
# coupler segment vs shafts A,B (couplers live under plate, shafts pass through all drive levels)
def segdist(p,q,x):
    u=q-p; t=np.clip(np.dot(x-p,u)/np.dot(u,u),0,1); return np.linalg.norm(p+u*t-x)
print("min distance coupler bar -> shafts (bar starts outside strap ring, ring r=0.16):")
for name,piv,oc,sg,ph,la in P:
    angs,cpl=res[name]; mA=mB=9
    for C,Bp in cpl:
        u=(Bp-C)/np.linalg.norm(Bp-C); p=C+u*0.16
        mA=min(mA,segdist(p,Bp,A)); mB=min(mB,segdist(p,Bp,B))
    print(" ",name,"to A",round(mA,3),"to B",round(mB,3))
# transmission angle range
for name,piv,oc,sg,ph,la in P:
    angs,cpl=res[name]; mus=[]
    for C,Bp in cpl:
        v1=C-Bp; v2=piv-Bp; mu=np.degrees(np.arccos(np.dot(v1,v2)/np.linalg.norm(v1)/np.linalg.norm(v2)))
        mus.append(min(mu,180-mu))
    print(" ",name,"min transmission angle",round(min(mus),1))
# dead-centre check: crank & coupler collinear at both ends -> wind torque on rocker gives 0 crank torque
for name,piv,oc,sg,ph,la in P:
    angs,cpl=res[name]
    for k in (0,-1):
        C,Bp=cpl[k]; cr=C; cp=Bp-C
        print(" ",name,"end" if k else "start","crank x coupler (0 = locked):",round(abs(cr[0]*cp[1]-cr[1]*cp[0]),6))
