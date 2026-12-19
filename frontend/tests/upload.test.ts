import assert from 'node:assert/strict'
import test from 'node:test'
import { uploadResource } from '../src/api/upload.ts'

test('chunk retries retain the same upload ID and resume at acknowledged offset', async () => {
  const original = globalThis.XMLHttpRequest
  const headers: Record<string,string>[] = []
  const results = [{status:0},{status:202,received:256*1024*1024},{status:201,id:'asset-id'}]
  class FakeRequest {
    status=0; response:unknown; responseType=''; upload={onprogress:null as ((event:{lengthComputable:boolean;loaded:number})=>void)|null}; onload:(()=>void)|null=null; onerror:(()=>void)|null=null; onabort:(()=>void)|null=null
    values:Record<string,string>={}
    open(){} setRequestHeader(key:string,value:string){this.values[key]=value}
    send(){headers.push(this.values);const result=results.shift()!;this.status=result.status;this.response=result;queueMicrotask(()=>result.status?this.onload?.():this.onerror?.())}
    abort(){this.onabort?.()}
  }
  Object.defineProperty(globalThis,'XMLHttpRequest',{value:FakeRequest,configurable:true,writable:true})
  try {
    const file={name:'课件.pptx',size:256*1024*1024+1,slice:()=>new Blob(['x'])} as File
    const result=await uploadResource(file,new AbortController().signal,()=>{})
    assert.equal(result.id,'asset-id')
    assert.equal(new Set(headers.map(item=>item['X-Upload-Id'])).size,1)
    assert.deepEqual(headers.map(item=>item['X-Upload-Offset']),['0','0',String(256*1024*1024)])
  } finally {Object.defineProperty(globalThis,'XMLHttpRequest',{value:original,configurable:true,writable:true})}
})
