const fs=require('node:fs');
const [,,match,output,expression]=process.argv;
async function main(){
 const tabs=await (await fetch('http://127.0.0.1:9222/json/list')).json();
 const target=tabs.find(t=>t.type==='page'&&t.url.includes(match));
 if(!target)throw Error('Target tab not found: '+match);
 const socket=new WebSocket(target.webSocketDebuggerUrl);
 await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject});
 let id=0;const pending=new Map();socket.onmessage=event=>{const message=JSON.parse(event.data);if(message.method==='Runtime.exceptionThrown')console.error('PAGE ERROR:',message.params.exceptionDetails.text,message.params.exceptionDetails.exception?.description);if(message.id&&pending.has(message.id)){const [resolve,reject]=pending.get(message.id);pending.delete(message.id);message.error?reject(Error(message.error.message)):resolve(message.result)}};
 const send=(method,params={})=>new Promise((resolve,reject)=>{const current=++id;pending.set(current,[resolve,reject]);socket.send(JSON.stringify({id:current,method,params}))});
 await send('Page.enable');await send('Runtime.enable');await send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 if(expression==='RELOAD'){await send('Page.reload',{ignoreCache:true});await new Promise(resolve=>setTimeout(resolve,1800))}else if(expression){const result=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});console.log(JSON.stringify(result.result?.value??result.result?.description??null))}
 await new Promise(resolve=>setTimeout(resolve,700));
 const result=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(output,Buffer.from(result.data,'base64'));console.log(output);socket.close();
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
