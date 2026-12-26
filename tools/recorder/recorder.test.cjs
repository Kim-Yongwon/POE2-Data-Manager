// Run with Node and Playwright. Never uses real screen capture.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch(process.platform==='win32'?{channel:'chrome'}:{});
 try{
 const page=await browser.newPage();
 page.on('pageerror',e=>console.error(e));
 await page.addInitScript(()=>{
   navigator.mediaDevices.getDisplayMedia=async opts=>{
     if(opts.audio!==false)throw Error('unexpected audio');
     const c=document.createElement('canvas');c.width=480;c.height=270;
     const ctx=c.getContext('2d');
     setInterval(()=>{ctx.fillStyle='hsl('+performance.now()/10+' 60% 50%)';ctx.fillRect(0,0,480,270)},16);
     const stream=c.captureStream(60);
     const t=window.testTrack=stream.getVideoTracks()[0];
     const settings=t.getSettings();
     t.getSettings=()=>({...settings,displaySurface:window.surface});
     return stream;
   };
 });
 await page.goto(pathToFileURL(__dirname+'/poe2-recorder.html').href);
 for(const surface of ['monitor','browser','window']){
   await page.evaluate(s=>window.surface=s,surface);
   await page.selectOption('#duration','5');
   await page.click('#start');
   if(surface!=='window'){
     assert.match(await page.innerText('#state'),/공유를 종료/);
     assert.equal(await page.evaluate(()=>testTrack.readyState),'ended');
   }
 }
 await page.waitForSelector('#save',{timeout:9000});
 assert.equal(await page.evaluate(()=>testTrack.readyState),'ended');
 console.log(await page.innerText('#stats'));
 await page.click('#slow');
 assert.equal(await page.evaluate(()=>document.querySelector('video').playbackRate),.25);
 await page.evaluate(()=>document.querySelector('video').play());
 await page.waitForFunction(()=>document.querySelector('video').currentTime>0.1);
 assert.equal(await page.evaluate(()=>document.querySelector('video').videoWidth),480);
 await page.evaluate(()=>{window.showSaveFilePicker=async()=>{throw new DOMException('cancel','AbortError')};document.querySelector('#pick').hidden=false});
 await page.click('#pick');
 assert.match(await page.innerText('#result'),/취소/);
 await page.evaluate(()=>{window.showSaveFilePicker=async opts=>{
   if(opts.startIn!=='downloads')throw Error('folder');
   let blob;
   return {createWritable:async()=>({write:async b=>{blob=b},close:async()=>{}}),
           getFile:async()=>new File([blob],opts.suggestedName)};
 }});
 await page.click('#pick');
 assert.match(await page.innerText('#result'),/저장 완료 · POE2-.*webm/);
 const [dl]=await Promise.all([page.waitForEvent('download'),page.click('#save')]);
 assert.match(dl.suggestedFilename(),/\.webm$/);
 assert.equal(await dl.failure(),null);
 assert.match(await page.innerText('#result'),/Ctrl\+J/);
 console.log('capture scope, stop, playback and download passed');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});