# 寛永通宝ふうの銭16枚（2段×8枚）とそばの器
import sys,math
from PIL import Image,ImageDraw,ImageFilter
bowl=Image.open(sys.argv[1]).convert('RGB'); out=sys.argv[2]
Z=2;W,H=832*Z,1216*Z
im=Image.new('RGB',(W,H),(255,236,170));d=ImageDraw.Draw(im)
cx,cy=W/2,H*0.46
for i in range(0,36,2):
    a,b=math.radians(i*10),math.radians(i*10+10);R=3000*Z
    d.polygon([(cx,cy),(cx+math.cos(a)*R,cy+math.sin(a)*R),(cx+math.cos(b)*R,cy+math.sin(b)*R)],fill=(255,214,110))
def coin(x,y,r):
    d.ellipse([x-r+5*Z,y-r+7*Z,x+r+5*Z,y+r+7*Z],fill=(150,95,30))
    d.ellipse([x-r,y-r,x+r,y+r],fill=(202,140,62),outline=(45,25,10),width=4*Z)
    q=r*0.80; d.ellipse([x-q,y-q,x+q,y+q],fill=(222,166,86),outline=(120,72,25),width=2*Z)
    d.arc([x-q+5*Z,y-q+5*Z,x+q-5*Z,y+q-5*Z],190,260,fill=(255,226,160),width=4*Z)
    s=r*0.27; d.rectangle([x-s-3*Z,y-s-3*Z,x+s+3*Z,y+s+3*Z],fill=(170,108,42)); d.rectangle([x-s,y-s,x+s,y+s],fill=(255,236,170),outline=(45,25,10),width=3*Z)
r=33*Z
x0=W/2-3.5*71*Z
for row in range(2):
    for c in range(8): coin(x0+c*71*Z,(255+row*82)*Z,r)
# 器（丸く切り抜く）
bx,by,bw=map(float,sys.argv[3:6]); D=int(330*Z)
s=bowl.width; b=bowl.crop((int(s*(bx-bw/2)),int(s*(by-bw/2)),int(s*(bx+bw/2)),int(s*(by+bw/2)))).resize((D,D),Image.LANCZOS)
m=Image.new('L',(D,D),0);ImageDraw.Draw(m).ellipse([4,4,D-4,D-4],fill=255)
X,Y=W//2-D//2,395*Z
d.ellipse([X-10*Z,Y-10*Z,X+D+10*Z,Y+D+10*Z],fill=(255,255,255),outline=(45,25,10),width=5*Z)
im.paste(b,(X,Y),m)
im=im.resize((832,1216),Image.LANCZOS);im.save(out,quality=94);Image.new('L',(832,1216),110).save(out[:-4]+'_depth.png')
