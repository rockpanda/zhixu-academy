export function captureFrame(source:string,seconds?:number):Promise<Blob>{
  return new Promise((resolve,reject)=>{
    const video=document.createElement('video');let target:number|undefined,finished=false,drawing=false
    function finish(error?:Error,blob?:Blob){if(finished)return;finished=true;clearTimeout(timer);video.onloadedmetadata=video.onloadeddata=video.onseeked=video.onerror=null;video.removeAttribute('src');video.load();if(error||!blob)reject(error||new Error('未能生成视频封面。'));else resolve(blob)}
    function draw(){if(finished||drawing||target===undefined||video.seeking||video.readyState<2||!video.videoWidth||Math.abs(video.currentTime-target)>.12)return;drawing=true;try{const canvas=document.createElement('canvas'),scale=Math.min(1,720/video.videoWidth);canvas.width=Math.max(1,Math.round(video.videoWidth*scale));canvas.height=Math.max(1,Math.round(video.videoHeight*scale));const ctx=canvas.getContext('2d');if(!ctx)throw new Error('无法绘制封面。');ctx.drawImage(video,0,0,canvas.width,canvas.height);canvas.toBlob(blob=>finish(undefined,blob||undefined),'image/jpeg',.86)}catch(reason){finish(reason as Error)}}
    const timer=setTimeout(()=>finish(new Error('抽帧超时，请重试或上传封面。')),9000)
    video.preload='auto';video.muted=true;video.playsInline=true
    video.onloadedmetadata=()=>{if(!Number.isFinite(video.duration)){finish(new Error('无法读取视频时长。'));return}target=Math.min(Math.max(0,seconds??Math.min(2,video.duration*.1)),Math.max(0,video.duration-.05));video.currentTime=target;draw()}
    video.onloadeddata=video.onseeked=draw;video.onerror=()=>finish(new Error('无法读取视频画面。'));video.src=source
  })
}
