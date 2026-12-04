# The full set of Foldy animations, as preview GIFs. Pixel grid 44 x 44, Foldy drawn near the middle.
from PIL import Image, ImageDraw
O,S,A='#6C63FF','#4C44D9','#FFC857'
K,P,LINE,BLUSH,SWEAT='#1b1b1b','#F5F1E8','#C9C2B6','#F7A1A1','#8FD3FF'
GW=44; SC=8; OX,OY=15,12                      # canvas size and where Foldy's body starts
def mix(c1,c2,t):
    a=[int(c1[i:i+2],16) for i in (1,3,5)]; b=[int(c2[i:i+2],16) for i in (1,3,5)]
    return '#%02x%02x%02x'%tuple(round(x+(y-x)*t) for x,y in zip(a,b))
def star(r,x,y,c=A): r+=[(x+1,y,1,3,c),(x,y+1,3,1,c)]
def foldy(arms='down',eyes='open',look=0,jump=0,page=0,dx=0,sweat=False,squash=0):
    """arms: down/up/mid/both/hold/toss   eyes: open/closed/happy/down   look: -1 left, 1 right
       page: how far the page is pulled up   squash: 1 = body pressed down (landing)"""
    bx,by,bw,bh=OX+dx,OY-jump+squash,14,13-squash
    r=[(bx,by-4,6,2,S),(bx,by-2,bw,bh+2,S)]
    r+=[(bx+2,by-4-page,bw-4,4+page,P),(bx+3,by-3-page,6,1,A),(bx+3,by-1-page,8,1,LINE)]   # the page (slides up when pulled)
    r+=[(bx,by,bw,bh,O),(bx,by+bh-1,bw,1,S)]
    star(r,bx+10,by+1)
    x1,x2,y=bx+3+look,bx+8+look,by+4
    for x in (x1,x2):
        if eyes=='open':   r+=[(x,y,3,3,K),(x+(2 if look>0 else 0),y,1,1,'#FFFFFF')]
        elif eyes=='happy':r+=[(x,y+1,1,1,K),(x+1,y,1,1,K),(x+2,y+1,1,1,K)]
        elif eyes=='down': r+=[(x,y+1,3,2,K),(x+1,y+1,1,1,'#FFFFFF')]
        else:              r+=[(x,y+2,3,1,K)]
    if eyes=='down': r+=[(x1,y-1,2,1,S),(x2+1,y-1,2,1,S)]          # little worried eyebrows
    r+=[(bx+2,y+3,2,1,BLUSH),(bx+10,y+3,2,1,BLUSH)]
    L,R,ay=bx,bx+bw,by+6
    legh=4-min(jump,2)
    r+=[(L+3,by+bh,3,legh,O),(R-6,by+bh,3,legh,O)]
    lu=[(L-2,ay-1,2,2,O),(L-3,ay-3,2,2,O),(L-4,ay-5,2,2,O)]; ld=[(L-2,ay,2,2,O),(L-3,ay+2,2,2,O)]
    ru=[(R,ay-1,2,2,O),(R+1,ay-3,2,2,O),(R+2,ay-5,2,2,O)]; rd=[(R,ay,2,2,O),(R+1,ay+2,2,2,O)]
    rm=[(R,ay-1,2,2,O),(R+2,ay-2,2,2,O)]
    lh=[(L-2,ay-1,2,2,O),(L-2,ay-3,2,2,O),(L-1,ay-5,2,2,O)]; rh=[(R,ay-1,2,2,O),(R,ay-3,2,2,O),(R-1,ay-5,2,2,O)]
    r+={'down':ld+rd,'up':ld+ru,'mid':ld+rm,'both':lu+ru,'hold':lh+rh,'toss':ld+rm}[arms]
    if sweat: r+=[(L-2,by,1,1,SWEAT),(L-3,by+1,3,2,SWEAT)]          # sweat drop on the left side
    return r
def canvas(bg): return Image.new('RGB',(GW*SC,GW*SC),bg)
def paint(im,rs):
    d=ImageDraw.Draw(im)
    for x,y,w,h,c in rs:
        if c: d.rectangle([round(x)*SC,round(y)*SC,(round(x)+w)*SC-1,(round(y)+h)*SC-1],fill=c)
    return im
def save(name,frames,durs,bg):
    ims=[paint(canvas(bg),f) for f in frames]
    ims[0].save(OUT+name,save_all=True,append_images=ims[1:],duration=durs,loop=0,disposal=2)
    return ims

def idle(bg):          # blink, look around, sometimes pull out the page and read it
    F,D=[],[]
    def add(rs,ms): F.append(rs); D.append(ms)
    add(foldy(),1400); add(foldy(eyes='closed'),110); add(foldy(),700)
    add(foldy(look=-1),700); add(foldy(),250); add(foldy(look=1),700); add(foldy(),500)
    for k in (1,2,3,4): add(foldy(arms='hold',page=k),90)
    add(foldy(arms='hold',page=4,look=-1),500); add(foldy(arms='hold',page=4,look=1),500); add(foldy(arms='hold',page=4,eyes='closed'),110); add(foldy(arms='hold',page=4),400)
    for k in (3,2,1,0): add(foldy(arms='hold' if k else 'down',page=k),90)
    add(foldy(),900); add(foldy(eyes='closed'),110); add(foldy(),600)
    return F,D
def working(bg):       # pages fly from the folder onto a little PDF pile; Foldy watches them land
    F,D=[],[]; pile_x=OX+19
    path=[(OX+4,OY-6),(OX+8,OY-10),(OX+13,OY-11),(OX+18,OY-8),(OX+20,OY-2),(OX+20,OY+4)]
    for n in range(4):
        h=n                                            # pile height before this page lands
        for i,(px,py) in enumerate(path):
            land=min(py, OY+14-h*2-5)
            rs=foldy(arms='toss' if i<2 else 'down', look=1, jump=1 if i==1 else 0)
            rs+=pile(pile_x,h)
            rs+=[(px,land,5,5,P),(px+1,land+1,3,1,A),(px+1,land+3,3,1,LINE)]
            F.append(rs); D.append(90)
        F.append(foldy(look=1)+pile(pile_x,h+1)); D.append(220)
    return F,D
def pile(x,h):
    rs=[]
    for i in range(h): rs+=[(x,OY+12-i*2,6,2,P),(x,OY+13-i*2,6,1,LINE),(x+1,OY+12-i*2,2,1,A)]
    return rs
def hop(bg):           # click: one small jump with a single star
    F,D=[],[]
    for j,ms in [(0,120),(-1,80),(2,80),(4,90),(4,90),(2,80),(0,80),(-1,90),(0,500)]:
        rs=foldy(eyes='happy' if j>0 else 'open', jump=max(j,0), squash=1 if j<0 else 0)
        if j>=2: star(rs,OX+15,OY-9-j)
        F.append(rs); D.append(ms)
    return F,D
def cheer(bg):         # conversion finished: jump, arms up, stars pop up above the head and fade
    STARS=[(OX-2,OY-2,0),(OX+15,OY-5,6),(OX+3,OY-7,12),(OX+16,OY,18),(OX+10,OY-7,24),(OX-3,OY-7,30)]
    JUMP=[0,1,2,3,3,2,1,0]+[0]*32; F,D=[],[]
    for i in range(len(JUMP)):
        rs=[]
        for sx,sy,st in STARS:
            t=(i-st)/10
            if t==0: rs.append((sx,sy,1,1,A))
            elif 0<t<=1: star(rs,sx-1,int(round(sy-t*4))-1,mix(A,BG,t**1.2))
        rs+=foldy(arms='both' if i<34 else 'down', eyes='happy' if i<34 else 'open', jump=JUMP[i])
        F.append(rs); D.append(90)
    D[-1]=900; return F,D
def zzz(rs,i,bg):
    for k in range(2):
        t=((i/24)+k/2)%1; x=OX+16+round(t*3); y=round(OY-1-t*12)
        c=mix('#B9B4FF',bg,max(0,(t-.4)/.6))
        rs+=[(x,y,4,1,c),(x+2,y+1,1,1,c),(x+1,y+2,1,1,c),(x,y+3,4,1,c)]
def sleep(bg):         # settings button: eyes closed, slow breathing, Z's float up and fade
    F,D=[],[]
    for i in range(24):
        rs=foldy(eyes='closed',squash=1 if (i//6)%2 else 0); zzz(rs,i,bg); F.append(rs); D.append(120)
    return F,D
def wake(bg):          # hover on the settings button: wakes up, pops up, waves
    F,D=[],[]
    seq=[(dict(eyes='closed'),400),(dict(eyes='closed',squash=1),150),(dict(eyes='open',jump=2),120),(dict(eyes='open'),150),
         (dict(arms='up'),180),(dict(arms='mid'),180),(dict(arms='up'),180),(dict(arms='mid'),180),(dict(arms='up'),180),(dict(),600)]
    for p,ms in seq: F.append(foldy(**p)); D.append(ms)
    return F,D
def worried(bg):       # a file failed: small shake, eyes down, sweat drop, then back to normal
    F,D=[],[]
    for dx,ms in [(0,150),(-1,70),(1,70),(-1,70),(1,70),(0,600)]:
        F.append(foldy(eyes='down',dx=dx,sweat=True)); D.append(ms)
    F.append(foldy(eyes='down')); D.append(400); F.append(foldy()); D.append(700)
    return F,D

if __name__=='__main__':
    import os; OUT='/mnt/project-files/mascot-previews/animations/'; os.makedirs(OUT,exist_ok=True)
    BG='#0F1A2E'
    for name,fn in [('1_idle',idle),('2_working',working),('3_click_hop',hop),('4_cheer',cheer),('5_sleep',sleep),('6_wake',wake),('7_worried',worried)]:
        F,D=fn(BG); save(f'foldy_{name}.gif',F,D,BG)
    # calm mode: one still pose for each moment
    from PIL import ImageFont
    fnt=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
    poses=[('Idle',foldy()),('Working',foldy(look=1)+pile(OX+19,3)),('Done',foldy(arms='both',eyes='happy')),('Sleeping',foldy(eyes='closed')),('Failed',foldy(eyes='down',sweat=True))]
    cell=GW*SC; sheet=Image.new('RGB',(len(poses)*cell,cell+40),BG); d=ImageDraw.Draw(sheet)
    for i,(n,rs) in enumerate(poses):
        sheet.paste(paint(canvas(BG),rs),(i*cell,0)); d.text((i*cell+20,cell+8),n,fill='#E8EEF7',font=fnt)
    sheet.save(OUT+'foldy_8_calm_mode_poses.png'); print('ok')
