import { ApiError } from './client.ts'

export interface UploadedResource { id: string; duration?: number; slides?: string[][]; pptImages?: number[]; status?: string }
interface UploadReply extends Partial<UploadedResource> { received?: number; error?: string }
const chunkSize = 256 * 1024 * 1024

function sendChunk(body: Blob, headers: Record<string,string>, signal: AbortSignal, onProgress: (loaded:number)=>void): Promise<{status:number;result:UploadReply}> {
  return new Promise((resolve,reject)=>{
    if(signal.aborted){reject(new DOMException('上传已取消','AbortError'));return}
    const request=new XMLHttpRequest()
    request.open('POST','/api/upload');request.responseType='json'
    for(const [key,value] of Object.entries(headers))request.setRequestHeader(key,value)
    const cancel=()=>request.abort()
    const finish=()=>signal.removeEventListener('abort',cancel)
    request.upload.onprogress=event=>{if(event.lengthComputable)onProgress(event.loaded)}
    request.onload=()=>{finish();const result=request.response||{};if(request.status===401)window.location.assign('/login');if([201,202,409].includes(request.status))resolve({status:request.status,result});else reject(new ApiError(result.error||'未能完成上传，请重试。',request.status))}
    request.onerror=()=>{finish();reject(new ApiError('上传连接中断，请重试。',0))}
    request.onabort=()=>{finish();reject(new DOMException('上传已取消','AbortError'))}
    signal.addEventListener('abort',cancel,{once:true});request.send(body)
  })
}

export async function uploadResource(file:File,signal:AbortSignal,onProgress:(percent:number)=>void,duration?:number):Promise<UploadedResource>{
  if (!file.size) throw new Error('文件为空。')
  // A stable upload ID lets the server replay a completed chunk response without creating a second asset.
  const uploadId=Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('')
  const base:Record<string,string>={'X-File-Name':encodeURIComponent(file.name),'X-Upload-Id':uploadId,'X-Upload-Total':String(file.size)}
  if(duration)base['X-Video-Duration']=String(duration)
  let offset=0
  while(offset<file.size){
    const end=Math.min(offset+chunkSize,file.size)
    const body=file.slice(offset,end)
    let reply:{status:number;result:UploadReply}|undefined
    for(let attempt=0;attempt<3;attempt++){
      try{reply=await sendChunk(body,{...base,'X-Upload-Offset':String(offset)},signal,loaded=>onProgress(Math.min(100,Math.floor(100*(offset+loaded)/file.size))));break}
      catch(reason){if(signal.aborted||attempt===2||!(reason instanceof ApiError)||(reason.status>0&&reason.status<500))throw reason}
    }
    if(!reply)throw new Error('未能完成上传。')
    if(reply.status===201&&reply.result.id)return reply.result as UploadedResource
    const received=Number(reply.result.received)
    if(!Number.isFinite(received)||received<=offset||received>=file.size)throw new Error(reply.result.error||'上传连接中断，请重试。')
    offset=received
  }
  throw new Error('未能完成上传。')
}
export function videoDuration(file:File):Promise<number>{
  return new Promise((resolve,reject)=>{
    const video=document.createElement('video'),url=URL.createObjectURL(file)
    function finish(error?:string){clearTimeout(timer);const duration=video.duration;video.onloadedmetadata=video.onerror=null;video.removeAttribute('src');video.load();URL.revokeObjectURL(url);if(error)reject(new Error(error));else if(Number.isFinite(duration)&&duration>0)resolve(duration);else reject(new Error('没有可用的视频时长。'))}
    const timer=setTimeout(()=>finish('读取视频超时。'),10000);video.onloadedmetadata=()=>finish();video.onerror=()=>finish('浏览器无法播放这个视频。');video.preload='metadata';video.src=url
  })
}
