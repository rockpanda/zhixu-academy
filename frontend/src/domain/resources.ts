import type {ResourceItem} from '../api/types.ts'
export const resourceStates: Record<string,string>={original:'原件可用',direct:'原画可播放',ready:'转换完成',queued:'等待转换',working:'转换中',failed:'转换失败'}
const stages: Record<string,string>={prepare:'准备课件','inspect-video':'检测播放格式','office-pdf':'导出 PDF','page-images':'生成逐页预览','standard-video':'生成标清视频','high-video':'生成高清视频','video-poster':'生成视频封面'}
export function resourceLabel(item:ResourceItem){
  const direct:Record<string,string>={queued:'原画可播放 · 等待生成清晰度',working:'原画可播放 · 正在生成清晰度',failed:'原画可播放 · 清晰度生成失败',ready:'原画及标清 / 高清可播放'}
  const quick:Record<string,string>={queued:'预览可用 · 等待原版式转换',working:'预览可用 · 正在转换原版式',failed:'预览可用 · 原版式转换失败'}
  const label=(item.direct&&direct[item.storage])||(item.quickPreview&&quick[item.storage])||resourceStates[item.storage]||'状态未知'
  return item.stage&&stages[item.stage]&&['working','failed'].includes(item.storage)?`${label} · ${stages[item.stage]}`:label
}
export function filterResources(items:ResourceItem[],filters:{query:string;category:string;type:string;status:string}){
  const query=filters.query.trim().toLowerCase()
  return items.filter(item=>!item.mime.startsWith('image/')&&item.filename.toLowerCase()!=='course-frame.jpg'&&(!query||item.filename.toLowerCase().includes(query))&&(!filters.type||(filters.type==='video')===item.mime.startsWith('video/'))&&(!filters.status||filters.status===item.storage)&&(!filters.category||(filters.category==='none'?!item.category:item.category===filters.category)))
}
