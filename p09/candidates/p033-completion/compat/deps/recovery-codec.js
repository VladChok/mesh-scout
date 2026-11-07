'use strict';
function createP031StateCodec(){
  const types={Uint8Array,Uint8ClampedArray,Int8Array,Uint16Array,Int16Array,Uint32Array,Int32Array,Float32Array,Float64Array,BigInt64Array,BigUint64Array,DataView};
  const b64=buffer=>{const a=new Uint8Array(buffer),parts=[];for(let i=0;i<a.length;i+=8192)parts.push(String.fromCharCode(...a.subarray(i,i+8192)));return btoa(parts.join(''));};
  const buffer=text=>{const s=atob(text),a=new Uint8Array(s.length);for(let i=0;i<s.length;i++)a[i]=s.charCodeAt(i);return a.buffer;};
  async function encode(value){
    const nodes=[],seen=new Map();
    async function ref(v){
      if(v===null)return ['null'];if(v===undefined)return ['undefined'];
      if(typeof v==='string'||typeof v==='boolean')return [typeof v,v];
      if(typeof v==='number')return ['number',Number.isNaN(v)?'NaN':v===Infinity?'+Infinity':v===-Infinity?'-Infinity':Object.is(v,-0)?'-0':v];
      if(typeof v==='bigint')return ['bigint',String(v)];
      if(typeof v!=='object')throw Error('UNSUPPORTED_SNAPSHOT_VALUE');
      if(seen.has(v))return ['ref',seen.get(v)];
      const id=nodes.length;seen.set(v,id);nodes.push(null);let n;
      if(v instanceof ArrayBuffer)n={type:'ArrayBuffer',base64:b64(v)};
      else if(ArrayBuffer.isView(v)){if(!types[v.constructor.name])throw Error('UNSUPPORTED_TYPED_VIEW');n={type:'View',constructor:v.constructor.name,offset:v.byteOffset,length:v.byteLength,buffer:await ref(v.buffer)};}
      else if(typeof File!=='undefined'&&v instanceof File)throw Error('UNSUPPORTED_SNAPSHOT_FILE');
      else if(typeof Blob!=='undefined'&&v instanceof Blob)n={type:'Blob',mime:v.type,base64:b64(await v.arrayBuffer())};
      else if(v instanceof Date)n={type:'Date',time:await ref(v.getTime())};
      else if(v instanceof RegExp)n={type:'RegExp',source:v.source,flags:v.flags,lastIndex:v.lastIndex};
      else if(v instanceof Map){n={type:'Map',entries:[]};for(const [k,x] of v)n.entries.push([await ref(k),await ref(x)]);}
      else if(v instanceof Set){n={type:'Set',entries:[]};for(const x of v)n.entries.push(await ref(x));}
      else{
        const proto=Object.getPrototypeOf(v);if(!Array.isArray(v)&&proto!==Object.prototype&&proto!==null)throw Error('UNSUPPORTED_SNAPSHOT_PROTOTYPE');
        if(Reflect.ownKeys(v).some(k=>typeof k==='symbol'))throw Error('UNSUPPORTED_SNAPSHOT_SYMBOL');
        n={type:Array.isArray(v)?'Array':'Object',...(Array.isArray(v)?{length:v.length}:{nullPrototype:proto===null}),entries:[]};
        for(const k of Object.keys(v))n.entries.push([k,await ref(v[k])]);
      }
      nodes[id]=n;return ['ref',id];
    }
    const root=await ref(value);return {format:'p031-structured-state/v1',root,nodes};
  }
  function decode(data){
    if(data?.format!=='p031-structured-state/v1'||!Array.isArray(data.nodes))throw Error('INVALID_STATE_FORMAT');
    const values=new Array(data.nodes.length);
    function val(r){
      if(!Array.isArray(r))throw Error('INVALID_STATE_REFERENCE');
      if(r[0]==='ref'){if(!Number.isSafeInteger(r[1])||r[1]<0||r[1]>=values.length)throw Error('INVALID_REF_ID');return values[r[1]];}
      if(r[0]==='null')return null;if(r[0]==='undefined')return undefined;
      if(r[0]==='string'||r[0]==='boolean')return r[1];
      if(r[0]==='number')return r[1]==='NaN'?NaN:r[1]==='+Infinity'?Infinity:r[1]==='-Infinity'?-Infinity:r[1]==='-0'?-0:r[1];
      if(r[0]==='bigint')return BigInt(r[1]);throw Error('INVALID_PRIMITIVE_TAG');
    }
    data.nodes.forEach((n,i)=>{
      switch(n.type){
        case 'Object':values[i]=n.nullPrototype?Object.create(null):{};break;
        case 'Array':values[i]=new Array(n.length);break;
        case 'ArrayBuffer':values[i]=buffer(n.base64);break;
        case 'Blob':values[i]=new Blob([buffer(n.base64)],{type:n.mime});break;
        case 'Date':values[i]=new Date(val(n.time));break;
        case 'RegExp':values[i]=new RegExp(n.source,n.flags);values[i].lastIndex=n.lastIndex;break;
        case 'Map':values[i]=new Map();break;case 'Set':values[i]=new Set();break;
        case 'View':break;default:throw Error('INVALID_NODE_TYPE');
      }
    });
    data.nodes.forEach((n,i)=>{if(n.type==='View'){const C=types[n.constructor],b=val(n.buffer);if(!C||!(b instanceof ArrayBuffer))throw Error('INVALID_TYPED_BUFFER');values[i]=n.constructor==='DataView'?new DataView(b,n.offset,n.length):new C(b,n.offset,n.length/C.BYTES_PER_ELEMENT);}});
    data.nodes.forEach((n,i)=>{
      if(n.type==='Object'||n.type==='Array')for(const [k,v] of n.entries)Object.defineProperty(values[i],k,{value:val(v),enumerable:true,writable:true,configurable:true});
      else if(n.type==='Map')for(const [k,v] of n.entries)values[i].set(val(k),val(v));
      else if(n.type==='Set')for(const v of n.entries)values[i].add(val(v));
    });return val(data.root);
  }
  async function hash(value){const bytes=new TextEncoder().encode(JSON.stringify(await encode(value)));return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('');}
  return {encode,decode,hash};
}
if(typeof module!=='undefined')module.exports={createP031StateCodec};
