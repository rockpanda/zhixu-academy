// Course covers are drawn locally so the learning workspace has no external image dependencies.
const palettes = {
  hero: ['#fff8f0','#f4e4d4','#ffe9d4','#fff6eb','#d7a074','#a86438'],
  cloud:['#efa870','#f9d8a9','#ed994c','#fff3ca','#c57537','#984c26'],
  ai:['#bdabd4','#eee0ee','#aba1d8','#ece5ff','#8d7ab9','#66639a'],
  team:['#e8ab73','#ffdfa5','#e7a46f','#fff0cf','#cf855e','#ac7054'],
  data:['#97a9be','#d9e3ec','#74a8d1','#e3f0ff','#518bb0','#497393'],
  design:['#d0aaab','#f2d8c8','#d29d91','#ffeddb','#b57b73','#9a7473'],
  ops:['#e9b67e','#fbe6be','#db995f','#fff1d5','#bd7947','#9d5e3e']
};
function paintArt(canvas) {
  const key=canvas.dataset.art, pal=palettes[key]||palettes.cloud, hero=key==='hero';
  const w=canvas.clientWidth||500,h=canvas.clientHeight||200,scale=Math.min(window.devicePixelRatio||1,2);
  if(!w||!h)return;
  canvas.width=w*scale; canvas.height=h*scale;
  const g=canvas.getContext('2d');g.scale(scale,scale);
  const grad=g.createLinearGradient(0,0,w,h);grad.addColorStop(0,pal[0]);if(hero)grad.addColorStop(.63,pal[2]);grad.addColorStop(1,pal[1]);g.fillStyle=grad;g.fillRect(0,0,w,h);
  const cx=hero?w*.77:w*.55,cy=hero?h*.69:h*.73;
  const s=hero?Math.min(w*.0022,h*.0042):Math.min(w*.0038,h*.0064);
  g.save();g.translate(cx,cy);g.scale(s,s);
  const p=(x,y,z)=>[(x-y)*.89,(x+y)*.41-z];
  function poly(points,fill,stroke,width=1){g.beginPath();points.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));g.closePath();if(fill){g.fillStyle=fill;g.fill()}if(stroke){g.strokeStyle=stroke;g.lineWidth=width;g.stroke()}}
  function line(points,c,l=1){g.beginPath();points.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));g.strokeStyle=c;g.lineWidth=l;g.stroke()}
  function shade(a,b,x,y){const e=g.createLinearGradient(-x,-y,x,y);e.addColorStop(0,a);e.addColorStop(1,b);return e}
  for(let i=-600;i<=600;i+=22){line([p(i,-600,0),p(i,600,0)],hero?'rgba(140,96,62,.10)':'rgba(255,255,255,.21)',.7);line([p(-600,i,0),p(600,i,0)],hero?'rgba(140,96,62,.10)':'rgba(255,255,255,.18)',.7)}
  g.save();g.scale(1,.30);const shadow=g.createRadialGradient(8,12,0,8,12,114);shadow.addColorStop(0,hero?'rgba(120,72,40,.18)':'rgba(58,63,70,.21)');shadow.addColorStop(1,hero?'rgba(120,72,40,0)':'rgba(58,63,70,0)');g.fillStyle=shadow;g.fillRect(-130,-130,290,290);g.restore();
  const outline=hero?'rgba(255,255,255,.92)':'rgba(255,255,255,.46)';
  function block(x,y,z,a,b,depth,top=pal[3],left=pal[4],right=pal[5]){const A=p(x,y,z),B=p(x+a,y,z),C=p(x+a,y+b,z),D=p(x,y+b,z),E=p(x+a,y,z-depth),F=p(x+a,y+b,z-depth),H=p(x,y+b,z-depth);
    poly([D,C,F,H],shade(left,right,100,75),outline,.8);poly([B,C,F,E],shade(right,left,90,60),outline,.7);poly([A,B,C,D],shade(top,pal[2],110,65),outline,1)}
  function ellipse(x,y,rx,ry,angle,color,width){g.beginPath();g.ellipse(x,y,rx,ry,angle,0,Math.PI*2);g.strokeStyle=color;g.lineWidth=width;g.stroke()}
  if(hero||key==='cloud'||key==='ops'){
    if(hero){ellipse(6,-43,153,53,-.39,'rgba(101,109,116,.22)',1);ellipse(7,-39,151,50,-.39,'rgba(101,109,116,.10)',1)}
    const base=hero?105:99;
    block(-base/2,-base/2,5,base,base,7);
    block(-base/2,-base/2,19,base,base,8,hero?'#e4e5e7':pal[3]);
    block(-base/2,-base/2,32,base,base,7,hero?'#fafafa':pal[3]);
    if(hero){
      for(let j=0;j<4;j++)for(let i=0;i<4;i++){block(-42+22*i,-42+22*j,34,18,18,2,'#ffffff','#d9dbdd','#b8bcc1')}
      block(-37,-37,53,74,74,7,'#fbfbfb');
      block(-30,-30,72,60,60,9,'#ebedef');
      block(-24,-24,111,48,48,32,'#ffffff','#dbdee0','#aeb3b8');
      for(let i=0;i<4;i++){line([p(-24+i*12,-24,111),p(-24+i*12,24,111)],'rgba(255,255,255,.35)',.7);line([p(-24,-24+i*12,111),p(24,-24+i*12,111)],'rgba(255,255,255,.35)',.7)}
      block(55,-48,56,12,12,12,'#e0a282');block(-64,48,51,7,7,7,'#e5e7ea');block(-62,-14,101,10,10,10,'#dce0e3');
      [[-113,13],[118,-110],[112,23],[-60,-129]].forEach(([x,y])=>{line([[x-3,y],[x+3,y]],'#9fa7ad',1);line([[x,y-3],[x,y+3]],'#9fa7ad',1)})
    }else{
      for(let j=0;j<2;j++)for(let i=0;i<2;i++){const z=key==='ops'?55+i*12+j*3:59+(i===0&&j===0?23:0);block(-43+i*46,-43+j*46,z,38,38,z-33)}
    }
  } else if(key==='ai'||key==='design'){
    // A continuous, folded ribbon with a changing surface normal.
    function point(t,v){const r=58+v*Math.cos(t/2);return [r*Math.cos(t)*1.23, r*Math.sin(t)*.46+v*Math.sin(t/2)-32+18*Math.sin(t*2+.5)]}
    const panels=[];for(let i=0;i<140;i++){const t=i/140*Math.PI*2,u=(i+1)/140*Math.PI*2;panels.push({t,depth:Math.sin(t),points:[point(t,-24),point(t,24),point(u,24),point(u,-24)]})}
    panels.sort((a,b)=>a.depth-b.depth);panels.forEach(({t,points})=>{const light=(Math.cos(t-.6)+1)*.5;const fill=key==='ai'?'hsl(259,34%,'+(40+light*45)+'%)':'hsl(12,42%,'+(47+light*39)+'%)';poly(points,fill,fill,1);line([points[0],points[3]],'rgba(255,255,255,.7)',1.6);line([points[1],points[2]],'rgba(255,255,255,.4)',1.3)});
  }else if(key==='team'){
    for(let k=0;k<13;k++){const t=k/12,theta=-1+t*1.9;g.save();g.translate((-1+t*2)*22,8);g.rotate(theta);const f=shade('#ffe3bb',k%2?'#d68c5c':'#f2b47c',40,80);poly([[-34,0],[7,-98],[22,-96],[4,5]],f,'rgba(255,237,205,.6)',1);g.restore()}
  }else{
    for(let j=0;j<3;j++){const yy=-j*23;g.beginPath();g.ellipse(0,yy,61,22,0,0,Math.PI);g.lineTo(-61,yy-17);g.ellipse(0,yy-17,61,22,0,Math.PI,0,true);g.closePath();g.fillStyle=shade(pal[4],pal[5],60,20);g.fill();g.beginPath();g.ellipse(0,yy-17,61,22,0,0,Math.PI*2);g.fillStyle=shade(pal[3],pal[2],60,20);g.fill();g.strokeStyle=outline;g.stroke()}
  }
  g.restore();
  if(hero){const fade=g.createLinearGradient(0,0,w*.69,0);fade.addColorStop(0,'#ffffff');fade.addColorStop(.49,'#ffffff');fade.addColorStop(1,'rgba(255,255,255,0)');g.fillStyle=fade;g.fillRect(0,0,w,h)}
}
let artObserver=new ResizeObserver(entries=>entries.forEach(e=>paintArt(e.target)));
function refreshArt(){artObserver.disconnect();document.querySelectorAll('canvas[data-art]').forEach(c=>{paintArt(c);artObserver.observe(c)})}
