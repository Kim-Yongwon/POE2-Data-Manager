using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Drawing;
using System.Diagnostics;
using System.Windows.Forms;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using System.Runtime.InteropServices;

using Windows.Graphics.Capture;
using Windows.Graphics.DirectX;
using Windows.Graphics.DirectX.Direct3D11;
using Windows.Media.Core;
using Windows.Media.MediaProperties;
using Windows.Media.Transcoding;
using Windows.Storage;
using Windows.Storage.Streams;
using System.Globalization;

[ComImport, Guid("3628E81B-3CAC-4C60-B7F4-23CE0E0C3356"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface WindowFactory {
 IntPtr CreateForWindow(IntPtr handle,ref Guid iid);
}

// D3D11 staging texture. Only the central rectangle crosses to system memory.
class CropReader:IDisposable{
 [ComImport,Guid("A9B3D012-3DF2-4EE3-B8D1-8695F457D3C1"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
 interface Access{IntPtr GetInterface(ref Guid id);}
 [StructLayout(LayoutKind.Sequential)] struct Desc{public int width,height,mips,array,format,samples,quality,usage,bind,cpu,misc;}
 [StructLayout(LayoutKind.Sequential)] struct Box{public int x,y,z,right,bottom,back;}
 [StructLayout(LayoutKind.Sequential)] struct MapData{public IntPtr ptr;public int pitch,depth;}
 delegate int CreateTexture(IntPtr d,ref Desc desc,IntPtr data,out IntPtr tex);
 delegate void CopyRegion(IntPtr c,IntPtr dst,int sub,int x,int y,int z,IntPtr src,int index,ref Box box);
 delegate int MapTexture(IntPtr c,IntPtr tex,int index,int type,int flags,out MapData data);
 delegate void UnmapTexture(IntPtr c,IntPtr tex,int index);
 static T Method<T>(IntPtr p,int n){return (T)(object)Marshal.GetDelegateForFunctionPointer(Marshal.ReadIntPtr(Marshal.ReadIntPtr(p),IntPtr.Size*n),typeof(T));}
 IntPtr tex,ctx;Box box;CopyRegion copy;MapTexture map;UnmapTexture unmap;
 byte[] bytes;int stride,rows;
 public CropReader(IntPtr device,IntPtr context,int width,int height,int w,int h){
  ctx=context;stride=w*4;rows=h;bytes=new byte[stride*h];
  int x=(width-w)/2,y=(height-h)/2;
  box=new Box{x=x,y=y,right=x+w,bottom=y+h,back=1};
  copy=Method<CopyRegion>(ctx,46);map=Method<MapTexture>(ctx,14);unmap=Method<UnmapTexture>(ctx,15);
  var desc=new Desc{width=w,height=h,mips=1,array=1,format=87,samples=1,usage=3,cpu=0x20000};
  Marshal.ThrowExceptionForHR(Method<CreateTexture>(device,5)(device,ref desc,IntPtr.Zero,out tex));
  Marshal.AddRef(ctx);
 }
 public IBuffer Read(IDirect3DSurface surface){
  var id=new Guid("6f15aaf2-d208-4e89-9ab4-489535d34f9c");
  var src=((Access)surface).GetInterface(ref id);
  try{return ReadTexture(src);}finally{Marshal.Release(src);}
 }
 IBuffer ReadTexture(IntPtr src){
  copy(ctx,tex,0,0,0,0,src,0,ref box);
  MapData data;Marshal.ThrowExceptionForHR(map(ctx,tex,0,1,0,out data));
  try{
   if(data.pitch<stride)throw new InvalidDataException("GPU stride");
   if(data.pitch==stride)Marshal.Copy(data.ptr,bytes,0,bytes.Length);
   else for(int y=0;y<rows;y++)Marshal.Copy(IntPtr.Add(data.ptr,y*data.pitch),bytes,y*stride,stride);
  }finally{unmap(ctx,tex,0);}
  using(var writer=new DataWriter()){writer.WriteBytes(bytes);return writer.DetachBuffer();}
 }
 public void Dispose(){if(tex!=IntPtr.Zero){Marshal.Release(tex);Marshal.Release(ctx);tex=IntPtr.Zero;}}
 [DllImport("d3d11.dll")] static extern int CreateDirect3D11SurfaceFromDXGISurface(IntPtr dxgi,out IntPtr surface);
 [StructLayout(LayoutKind.Sequential)] struct Initial{public IntPtr data;public int pitch,slice;}
 public static IDirect3DSurface Pattern(IntPtr dev,int w,int h){
  var desc=new Desc{width=w,height=h,mips=1,array=1,format=87,samples=1,bind=8};
  var data=new byte[w*h*4];data[((h-720)/2*w+(w-1280)/2)*4]=123;
  var pin=GCHandle.Alloc(data,GCHandleType.Pinned);
  var mem=Marshal.AllocHGlobal(Marshal.SizeOf(typeof(Initial)));
  IntPtr src=IntPtr.Zero,dx=IntPtr.Zero,surf=IntPtr.Zero;
  try{
   Marshal.StructureToPtr(new Initial{data=pin.AddrOfPinnedObject(),pitch=w*4},mem,false);
   Marshal.ThrowExceptionForHR(Method<CreateTexture>(dev,5)(dev,ref desc,mem,out src));
   var id=new Guid("cafcb56c-6ac3-4889-bf47-9e23bbd260ec");
   Marshal.ThrowExceptionForHR(Marshal.QueryInterface(src,ref id,out dx));
   Marshal.ThrowExceptionForHR(CreateDirect3D11SurfaceFromDXGISurface(dx,out surf));
   return (IDirect3DSurface)Marshal.GetObjectForIUnknown(surf);
  }finally{pin.Free();Marshal.FreeHGlobal(mem);foreach(var p in new[]{src,dx,surf})if(p!=IntPtr.Zero)Marshal.Release(p);}
 }
}

class Capture {
 public bool crop;
 public int dropped,received;
 public double maxRead,elapsedMs,flushMs;
 public List<double> arrivals=new List<double>(),copies=new List<double>();
 int slow;
 static bool TooSlow(double ms,ref int streak){
  streak=ms>=75?streak+1:0;
  return ms>=250||streak>=3;
 }
 public static void GuardTest(){
  int streak=0;
  foreach(double ms in new double[]{5,120,120,5,80,80})if(TooSlow(ms,ref streak))throw new Exception("false alarm");
  if(!TooSlow(80,ref streak)||!TooSlow(250,ref streak))throw new Exception("guard failed");
 }
 public static void CheckCrop(){
  using(var dev=Device((d,c)=>{
   using(var reader=new CropReader(d,c,3840,2160,1280,720))
   using(var surface=CropReader.Pattern(d,3840,2160)){
    for(int i=0;i<30;i++)using(var r=DataReader.FromBuffer(reader.Read(surface))){
     if(r.UnconsumedBufferLength!=1280*720*4||r.ReadByte()!=123)throw new InvalidDataException("crop test");
    }
   }
  })){}
 }
 readonly System.Collections.Concurrent.BlockingCollection<Tuple<long,IBuffer>> queue=new System.Collections.Concurrent.BlockingCollection<Tuple<long,IBuffer>>(12);
 void Enqueue(double wall,long t,CropReader reader,IDirect3DSurface surface){
  received++;
  var read=Stopwatch.StartNew();
  var buf=reader.Read(surface);
  double ms=read.Elapsed.TotalMilliseconds;
  maxRead=Math.Max(maxRead,ms);
  arrivals.Add(wall);copies.Add(ms);
  if(TooSlow(ms,ref slow)){note="복사 지연으로 조기 중지";stop=true;}
  if(!queue.TryAdd(Tuple.Create(t,buf)))dropped++;
 }
 void Produce(Direct3D11CaptureFramePool pool,AutoResetEvent signal,CropReader reader,Windows.Graphics.SizeInt32 size,int seconds){
  try{
   if(pool==null){
    using(var dev=Device((d,c)=>{
     using(var synthetic=new CropReader(d,c,3840,2160,1280,720))
     using(var surface=CropReader.Pattern(d,3840,2160)){
      var watch=Stopwatch.StartNew();
      for(int i=0;i<seconds*60&&!stop;i++){
       while(watch.Elapsed.Ticks<i*10000000L/60)Thread.Sleep(1);
       Enqueue(watch.Elapsed.TotalMilliseconds,watch.Elapsed.Ticks,synthetic,surface);
      }
     }
    })){}
    return;
   }
   var clock=Stopwatch.StartNew();long first=-1,prev=-1,last=0;
   while(!stop){
    if(clock.ElapsedMilliseconds-last>2800){note="입력 중단 또는 최소화";break;}
    if(clock.ElapsedMilliseconds>seconds*1000+1500){note="입력 시간 초과";break;}
    using(var frame=pool.TryGetNextFrame()){
     if(frame==null){signal.WaitOne(20);continue;}
     if(frame.ContentSize.Width!=size.Width||frame.ContentSize.Height!=size.Height){note="창 크기 변경";break;}
     long stamp=frame.SystemRelativeTime.Ticks;
     if(first<0)first=stamp;
     long t=stamp-first;
     if(t>=seconds*10000000L)break;
     if(prev>=0&&t-prev<140000)continue;
     prev=t;last=clock.ElapsedMilliseconds;
     Enqueue(clock.Elapsed.TotalMilliseconds,t,reader,frame.Surface);
     if(clock.ElapsedMilliseconds>=seconds*1000+200){note="실시간 제한으로 조기 중지";break;}
    }
   }
  }catch(Exception ex){note=ex.GetType().Name+" "+ex.Message;}
  finally{queue.CompleteAdding();}
 }

 [DllImport("d3d11.dll")] static extern int D3D11CreateDevice(IntPtr adapter,int type,IntPtr sw,uint flags,IntPtr levels,uint count,uint version,out IntPtr dev,out int feature,out IntPtr context);
 [DllImport("d3d11.dll")] static extern int CreateDirect3D11DeviceFromDXGIDevice(IntPtr dxgi,out IntPtr device);
 static IDirect3DDevice Device(Action<IntPtr,IntPtr> configure){
  IntPtr d,c,x=IntPtr.Zero,y=IntPtr.Zero; int f;
  Marshal.ThrowExceptionForHR(D3D11CreateDevice(IntPtr.Zero,1,IntPtr.Zero,32,IntPtr.Zero,0,7,out d,out f,out c));
  try{
   Guid id=new Guid("54ec77fa-1377-44e6-8c32-88fd5f44c84c");
   Marshal.ThrowExceptionForHR(Marshal.QueryInterface(d,ref id,out x));
   Marshal.ThrowExceptionForHR(CreateDirect3D11DeviceFromDXGIDevice(x,out y));
   if(configure!=null)configure(d,c);
   return (IDirect3DDevice)Marshal.GetObjectForIUnknown(y);
  }finally{foreach(var p in new[]{d,c,x,y})if(p!=IntPtr.Zero)Marshal.Release(p);}
 }
 static GraphicsCaptureItem Item(IntPtr window){
  var fac=(WindowFactory)System.Runtime.InteropServices.WindowsRuntime.WindowsRuntimeMarshal.GetActivationFactory(typeof(GraphicsCaptureItem));
  var id=new Guid("79C3F95B-31F7-4EC2-A464-632EF5D30760");
  IntPtr p=fac.CreateForWindow(window,ref id);
  try{return (GraphicsCaptureItem)Marshal.GetObjectForIUnknown(p);}finally{Marshal.Release(p);}
 }
 public volatile bool stop;
 public volatile int count;
 public List<long> pts=new List<long>();
 public string note="";
 public Action<string> status;
 static void Wait(Windows.Foundation.IAsyncInfo op){
  while(op.Status==Windows.Foundation.AsyncStatus.Started)Thread.Sleep(10);
  if(op.Status==Windows.Foundation.AsyncStatus.Error)throw op.ErrorCode;
  if(op.Status!=Windows.Foundation.AsyncStatus.Completed)throw new Exception("작업 취소");
 }
 static T Get<T>(Windows.Foundation.IAsyncOperation<T> op){Wait(op);return op.GetResults();}
 public string mode="Windows Graphics Capture";
 public bool compat;
 [DllImport("winmm.dll")] static extern uint timeBeginPeriod(uint n);
 [DllImport("winmm.dll")] static extern uint timeEndPeriod(uint n);
 public void Record(IntPtr hwnd,string path,int seconds){
  bool timer=timeBeginPeriod(1)==0;
  try{Run(hwnd,path,seconds);}finally{if(timer)timeEndPeriod(1);}
 }
 void Run(IntPtr hwnd,string path,int seconds){
  bool test=hwnd==IntPtr.Zero;
  using(var pixels=compat?new WindowPixels(hwnd):null){
  if(!test&&!compat&&!GraphicsCaptureSession.IsSupported())throw new Exception("Windows 창 캡처를 지원하지 않습니다.");
  var item=test||compat?null:Item(hwnd);var size=compat?pixels.size:test?new Windows.Graphics.SizeInt32{Width=1920,Height=1080}:item.Size;
  if(size.Width<64||size.Height<64)throw new Exception("창을 복원하고 다시 시도하세요.");
  double scale=Math.Min(1,Math.Min(1920.0/size.Width,1080.0/size.Height));
  uint w=(uint)(size.Width*scale/2)*2,h=(uint)(size.Height*scale/2)*2;
  if(crop){w=Math.Min(1280u,w);h=Math.Min(720u,h);}
  CropReader reader=null;
  var profile=MediaEncodingProfile.CreateMp4(VideoEncodingQuality.HD1080p);
  profile.Audio=null;profile.Video.Width=w;profile.Video.Height=h;
  profile.Video.FrameRate.Numerator=60;profile.Video.FrameRate.Denominator=1;profile.Video.Bitrate=16000000;
  var input=VideoEncodingProperties.CreateUncompressed(MediaEncodingSubtypes.Bgra8,crop?w:(uint)size.Width,crop?h:(uint)size.Height);
  input.FrameRate.Numerator=60;input.FrameRate.Denominator=1;
  var src=new MediaStreamSource(new VideoStreamDescriptor(input));
  src.BufferTime=TimeSpan.Zero;
  src.Starting+=(s,a)=>a.Request.SetActualStartPosition(TimeSpan.Zero);
  var folder=Get(StorageFolder.GetFolderFromPathAsync(Path.GetDirectoryName(path)));
  var file=Get(folder.CreateFileAsync(Path.GetFileName(path),CreationCollisionOption.FailIfExists));
  using(var stream=Get(file.OpenAsync(FileAccessMode.ReadWrite)))
  using(var device=item==null?null:Device(crop?(Action<IntPtr,IntPtr>)((d,c)=>reader=new CropReader(d,c,size.Width,size.Height,(int)w,(int)h)):null))
  using(reader)
  using(var pool=item==null?null:Direct3D11CaptureFramePool.CreateFreeThreaded(device,DirectXPixelFormat.B8G8R8A8UIntNormalized,crop?3:6,size))
  using(var session=item==null?null:pool.CreateCaptureSession(item)){
   var signal=new AutoResetEvent(false);
   if(item!=null)pool.FrameArrived+=(s,a)=>signal.Set();
   if(item!=null)item.Closed+=(s,a)=>{stop=true;signal.Set();};
   var clock=new Stopwatch();long first=-1;long last=0,next=0;
   var pattern=test?new byte[1920*1080*4]:null;
   src.SampleRequested+=(s,a)=>{
    try{
     if(crop){
      Tuple<long,IBuffer> entry;
      if(!queue.TryTake(out entry,4000)){if(!queue.IsCompleted){stop=true;note="캡처 대기 초과";}a.Request.Sample=null;return;}
      a.Request.Sample=MediaStreamSample.CreateFromBuffer(entry.Item2,TimeSpan.FromTicks(entry.Item1));
      pts.Add(entry.Item1);count=pts.Count;return;
     }
     while(!stop&&clock.ElapsedMilliseconds<seconds*1000){
      if(clock.ElapsedMilliseconds-last>2800){note="입력 중단 또는 최소화";break;}
      if(compat){
       long now=clock.Elapsed.Ticks;
       if(now<next){Thread.Sleep(1);continue;}
       next=Math.Max(next+166667,now+140000);
       var data=pixels.Grab();
       if(first<0)first=now;
       a.Request.Sample=MediaStreamSample.CreateFromBuffer(data,TimeSpan.FromTicks(now-first));
       pts.Add(now-first);count++;last=clock.ElapsedMilliseconds;return;
      }
      if(test){
       long now=clock.Elapsed.Ticks;
       if(now<count*10000000L/60){Thread.Sleep(1);continue;}
       var bytes=pattern;
       Array.Clear(bytes,0,bytes.Length);
       for(int y=0;y<1080;y++)bytes[(y*1920+count*6%1920)*4+1]=255;
       using(var writer=new DataWriter()){writer.WriteBytes(bytes);a.Request.Sample=MediaStreamSample.CreateFromBuffer(writer.DetachBuffer(),TimeSpan.FromTicks(now));}
       pts.Add(now);count++;last=clock.ElapsedMilliseconds;return;
      }
      var frame=pool.TryGetNextFrame();
      if(frame==null){signal.WaitOne(35);continue;}
      if(frame.ContentSize.Width!=size.Width||frame.ContentSize.Height!=size.Height){frame.Dispose();note="창 크기 변경";break;}
      long stamp=frame.SystemRelativeTime.Ticks;
      if(first<0)first=stamp;
      long t=stamp-first;
      if(pts.Count>0 && t-pts[pts.Count-1]<140000){frame.Dispose();continue;}
      var sample=MediaStreamSample.CreateFromDirect3D11Surface(frame.Surface,TimeSpan.FromTicks(t));
      sample.Processed+=(o,e)=>frame.Dispose();
      pts.Add(t);count=pts.Count;last=clock.ElapsedMilliseconds;
      a.Request.Sample=sample;return;
     }
    }catch(Exception ex){note=ex.Message;}
    stop=true;a.Request.Sample=null;
   };
   var enc=new MediaTranscoder{HardwareAccelerationEnabled=true};
   var prepared=Get(enc.PrepareMediaStreamSourceTranscodeAsync(src,stream,profile));
   if(!prepared.CanTranscode)throw new Exception("H.264 준비 실패 "+prepared.FailureReason);
   status(w+" × "+h+" · "+seconds+"초");
   clock.Start();if(item!=null)session.StartCapture();
   Task producer=crop?Task.Factory.StartNew(()=>Produce(pool,signal,reader,size,seconds),CancellationToken.None,TaskCreationOptions.LongRunning,TaskScheduler.Default):null;
   try{Wait(prepared.TranscodeAsync());}
   finally{stop=true;if(producer!=null)producer.Wait();}
   elapsedMs=clock.Elapsed.TotalMilliseconds;
   Get(stream.FlushAsync());
   flushMs=clock.Elapsed.TotalMilliseconds-elapsedMs;
   GC.KeepAlive(item);
   }
  }
 }
}

class WindowPixels:IDisposable{
 [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr hwnd,IntPtr dc,uint flags);
 [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr hwnd,out Rectangle rect);
 [DllImport("user32.dll")] static extern bool IsIconic(IntPtr hwnd);
 readonly IntPtr window;readonly Bitmap source,output;readonly Graphics src,dst;
 readonly byte[] buffer;public Windows.Graphics.SizeInt32 size;
 public WindowPixels(IntPtr hwnd){
  window=hwnd;Rectangle r;
  if(!GetClientRect(window,out r)||r.Width<64||r.Height<64)throw new Exception("게임 창 크기를 확인해 주세요.");
  double f=Math.Min(1,Math.Min(1280.0/r.Width,720.0/r.Height));
  size=new Windows.Graphics.SizeInt32{Width=2*(int)(f*r.Width/2),Height=2*(int)(f*r.Height/2)};
  source=new Bitmap(r.Width,r.Height,System.Drawing.Imaging.PixelFormat.Format32bppRgb);
  output=new Bitmap(size.Width,size.Height,System.Drawing.Imaging.PixelFormat.Format32bppRgb);
  src=Graphics.FromImage(source);dst=Graphics.FromImage(output);
  dst.InterpolationMode=System.Drawing.Drawing2D.InterpolationMode.NearestNeighbor;
  buffer=new byte[size.Width*size.Height*4];
 }
 public IBuffer Grab(){
  Rectangle r;
  if(IsIconic(window)||!GetClientRect(window,out r)||r.Width!=source.Width||r.Height!=source.Height)throw new Exception("창 크기 변경 또는 최소화");
  var dc=src.GetHdc();
  try{if(!PrintWindow(window,dc,3))throw new Exception("창 이미지 수신 실패");}
  finally{src.ReleaseHdc(dc);}
  dst.DrawImage(source,new Rectangle(0,0,size.Width,size.Height));
  var data=output.LockBits(new Rectangle(0,0,size.Width,size.Height),System.Drawing.Imaging.ImageLockMode.ReadOnly,output.PixelFormat);
  try{Marshal.Copy(data.Scan0,buffer,0,buffer.Length);}finally{output.UnlockBits(data);}
  bool visible=false;
  for(int i=0;i<buffer.Length;i+=508)if(buffer[i]>16||buffer[i+1]>16||buffer[i+2]>16){visible=true;break;}
  if(!visible)throw new Exception("검은 화면 감지 · 창 모드에서 다시 시도하세요.");
  using(var writer=new DataWriter()){writer.WriteBytes(buffer);return writer.DetachBuffer();}
 }
 public void Dispose(){src.Dispose();dst.Dispose();source.Dispose();output.Dispose();}
}

static class Analysis {
 // Single video track, non-fragmented MP4 produced by MediaTranscoder.
 static long U(byte[] b,int pos){
  return ((long)b[pos]<<24)|((long)b[pos+1]<<16)|((long)b[pos+2]<<8)|b[pos+3];
 }
 static Dictionary<string,int> boxes(byte[] b,int p,int end){
  var result=new Dictionary<string,int>();
  while(p+8<=end){
   long n=U(b,p);
   if(n<8||n>end-p)throw new InvalidDataException("MP4 box");
   string key=Encoding.ASCII.GetString(b,p+4,4);
   if(key=="trak"&&result.ContainsKey(key))throw new InvalidDataException("multiple tracks");
   result[key]=p;p+=(int)n;
  }
  return result;
 }
 static int[] Expand(byte[] b,int p,int count,bool signed){
  var list=new List<int>();
  long n=U(b,p+12);
  if(n>count||16+8*n>U(b,p))throw new InvalidDataException("MP4 table");
  for(int i=0;i<n;i++){
   long reps=U(b,p+16+i*8),v=U(b,p+20+i*8);
   if(reps+list.Count>count||(!signed && v>int.MaxValue))throw new InvalidDataException();
   for(int j=0;j<reps;j++)list.Add(unchecked((int)v));
  }
  if(list.Count!=count)throw new InvalidDataException("프레임 수 불일치");
  return list.ToArray();
 }
 public static double[] FileTimes(string path){
  byte[] b=null;
  using(var f=File.OpenRead(path)){
   var head=new byte[8];
   while(f.Read(head,0,8)==8){
    long n=U(head,0);
    if(n<8||n-8>f.Length-f.Position)throw new InvalidDataException("MP4 크기");
    if(Encoding.ASCII.GetString(head,4,4)=="moov"){
     if(n>16000000)throw new InvalidDataException();
     b=new BinaryReader(f).ReadBytes((int)n-8);break;
    }
    f.Position+=n-8;
   }
  }
  if(b==null)throw new InvalidDataException("MP4 저장 미완료");
  var map=boxes(b,0,b.Length);double scale=0;
  foreach(var key in new[]{"trak","mdia","minf","stbl"}){
   int p=map[key]; map=boxes(b,p+8,p+(int)U(b,p));
   if(key=="mdia"){int m=map["mdhd"];scale=U(b,m+(b[m+8]==1?28:20));}
  }
  int count=(int)U(b,map["stsz"]+16);
  if(count<2||count>50000||scale<=0)throw new InvalidDataException("영상 샘플 부족");
  int[] dt=Expand(b,map["stts"],count,false),ct=new int[count];
  if(map.ContainsKey("ctts")){int p=map["ctts"];ct=Expand(b,p,count,b[p+8]==1);}
  long t=0;var pts=new double[count];
  for(int i=0;i<count;i++){pts[i]=(t+ct[i])*1000.0/scale;t+=dt[i];}
  Array.Sort(pts);return pts;
 }
 static string Stats(double[] t,out bool ok){
  var g=t.Skip(1).Select((x,i)=>x-t[i]).OrderBy(x=>x).ToArray();
  double fps=g.Length*1000/(t.Last()-t[0]),p95=g[(int)((g.Length-1)*.95)];
  ok=fps>=55&&g.First()>0&&g.Last()<=50&&p95<=25;
  return String.Format(CultureInfo.InvariantCulture,"{0}장 · {1:F2} fps · 95% 간격 {2:F1} ms · 최대 {3:F1} ms",t.Length,fps,p95,g.Last());
 }
 public static string Report(string path,Capture cap,int seconds){
  var input=cap.pts.Select(x=>x/10000.0).ToArray();
  var pts=FileTimes(path);bool a,b;
  if(input.Length<2)throw new InvalidDataException("캡처 프레임 부족");
  string dir=Path.ChangeExtension(path,null);
  var csv=new StringBuilder("frame,input_ms,mp4_presentation_ms\r\n");
  for(int i=0;i<Math.Max(pts.Length,input.Length);i++)
   csv.AppendLine(i+","+(i<input.Length?input[i].ToString("F4",CultureInfo.InvariantCulture):"")+","+(i<pts.Length?pts[i].ToString("F4",CultureInfo.InvariantCulture):""));
  File.WriteAllText(dir+".csv",csv.ToString());
  if(cap.crop){
   var raw=new StringBuilder("index,arrival_wall_ms,copy_ms").AppendLine();
   for(int i=0;i<cap.copies.Count;i++)raw.AppendLine(String.Format(CultureInfo.InvariantCulture,"{0},{1:F3},{2:F3}",i,cap.arrivals[i],cap.copies[i]));
   File.WriteAllText(dir+".capture.csv",raw.ToString());
  }
  string summary="입력   "+Stats(input,out a)+"\r\nMP4   "+Stats(pts,out b);
  bool ok=a&&b&&input.Length==pts.Length&&pts.Last()-pts.First()>=seconds*1000-350&&cap.note=="";
  if(cap.crop){
   ok=ok&&cap.dropped==0;
   summary+="\r\n캡처 "+cap.received+"장 · 대기열 누락 "+cap.dropped+"장 · 최대 복사 "+cap.maxRead.ToString("F1")+" ms";
  }
  string msg=(ok?"프레임 간격 양호":"정밀 측정 주의")+"  "+cap.note+"\r\n"+summary;
  File.WriteAllText(dir+".txt",msg+"\r\n"+path+"\r\n녹화 및 인코딩 "+cap.elapsedMs.ToString("F0")+" ms · 파일 플러시 "+cap.flushMs.ToString("F0")+" ms\r\n"+cap.mode+" · H.264 하드웨어 가속 요청 (실제 인코더 미확인)\r\n프레임 간격 검사만 수행. 중복 화면과 공격 동작은 별도 판독.",Encoding.UTF8);
  return msg;
 }
}

class Probe:Form{
 int n;readonly string folder;
 public Probe(string path){folder=path;ClientSize=new Size(1280,720);ShowInTaskbar=false;StartPosition=FormStartPosition.Manual;Location=new Point(-10000,-10000);Text="POE2 synthetic test";}
 protected override void OnPaint(PaintEventArgs e){e.Graphics.Clear(Color.FromArgb(12,n++%255,168));e.Graphics.FillRectangle(Brushes.Orange,n%500,0,100,350);}
 protected override async void OnShown(EventArgs e){
  base.OnShown(e);var timer=new System.Windows.Forms.Timer{Interval=16};timer.Tick+=(s,a)=>Invalidate();timer.Start();
  var hwnd=Handle;
  foreach(string mode in new[]{"crop","encoder","window","compat"}){
   var cap=new Capture{mode=mode,crop=mode=="crop",compat=mode=="compat",status=s=>{}};
   string path=Path.Combine(folder,mode+DateTime.Now.Ticks+".mp4");
   string msg;
   try{
    await Task.Run(()=>cap.Record(mode=="encoder"||mode=="crop"?IntPtr.Zero:hwnd,path,5));msg=Analysis.Report(path,cap,5);
   }catch(Exception ex){msg=ex.Message+" "+cap.note;Environment.ExitCode=1;}
   File.AppendAllText(Path.Combine(folder,"probe.log"),mode+" "+msg+"\r\n",Encoding.UTF8);
  }
  timer.Stop();Close();
 }
}

class Recorder:Form {
 [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h,out uint id);
 delegate bool Each(IntPtr h,IntPtr arg);
 [DllImport("user32.dll")] static extern bool EnumWindows(Each cb,IntPtr arg);
 static IntPtr Find(){
  IntPtr result=IntPtr.Zero;
  EnumWindows((h,a)=>{
   if(!IsWindowVisible(h))return true;
   uint pid;GetWindowThreadProcessId(h,out pid);
   try{using(var p=Process.GetProcessById((int)pid)){
    if(new[]{"pathofexile_kg","pathofexile","pathofexile_x64","pathofexilesteam","pathofexile_x64steam","pathofexile2"}.Contains(p.ProcessName.ToLowerInvariant())){
     if(result!=IntPtr.Zero){result=new IntPtr(-1);return false;}result=h;
    }
   }}catch(ArgumentException){}catch(InvalidOperationException){}catch(System.ComponentModel.Win32Exception){}
   return true;
  },IntPtr.Zero);
  return result;
 }
 static string folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyVideos),"POE2");
 [STAThread] static void Main(string[] args){
  SetProcessDPIAware();Application.EnableVisualStyles();
  if(args.Contains("--test")){
   string dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"checks");
   Directory.CreateDirectory(dir);
   using(var form=new Recorder()){
    var handle=form.Handle;
    var game=Find();
    File.AppendAllText(Path.Combine(dir,"probe.log"),"UI OK · game "+(game==IntPtr.Zero?"not visible":game==new IntPtr(-1)?"multiple":"detected")+" · "+folder+"\r\n",Encoding.UTF8);
   }
   try{global::Capture.GuardTest();global::Capture.CheckCrop();File.AppendAllText(Path.Combine(dir,"probe.log"),"4K crop OK\r\n");}
   catch(Exception ex){File.AppendAllText(Path.Combine(dir,"probe.log"),"crop failed "+ex.GetType()+" "+ex.HResult+" "+ex.Message+"\r\n");Environment.ExitCode=1;}
   Application.Run(new Probe(dir));return;
  }
  Application.Run(new Recorder());
 }
 Button go=new Button(),open=new Button(),end=new Button();
 ComboBox duration=new ComboBox(),mode=new ComboBox();
 Label info=new Label(),stats=new Label(),path=new Label();
 Capture current;bool busy;
 Color gold=Color.FromArgb(244,195,116);
 void Add(Control c,int x,int y,int w,int h,string value){
  c.SetBounds(x,y,w,h);c.Text=value;c.ForeColor=ForeColor;
  if(c is Button){var b=(Button)c;b.FlatStyle=FlatStyle.Flat;b.FlatAppearance.BorderSize=0;b.BackColor=Color.FromArgb(49,66,83);}
  if(c is ComboBox){var cb=(ComboBox)c;cb.DropDownStyle=ComboBoxStyle.DropDownList;cb.BackColor=Color.FromArgb(42,52,65);cb.FlatStyle=FlatStyle.Flat;}
  Controls.Add(c);
 }
 public Recorder(){
  Text="POE2 Data Manager  /  전투 녹화  v2.1";Font=new Font("Malgun Gothic",11);
  AutoScaleMode=AutoScaleMode.Dpi;AutoScaleDimensions=new SizeF(96,96);
  ClientSize=new Size(680,437);FormBorderStyle=FormBorderStyle.FixedSingle;MaximizeBox=false;
  StartPosition=FormStartPosition.CenterScreen;BackColor=Color.FromArgb(17,24,33);ForeColor=Color.WhiteSmoke;
  var title=new Label();Add(title,26,22,610,44,"검 베기   /   태세 전환 측정");title.Font=new Font(Font.FontFamily,17,FontStyle.Bold);title.ForeColor=gold;
  Add(new Label(),27,72,630,34,"게임 창만 녹화합니다. 시작 후 3초 안에 게임으로 돌아가세요.");
  Add(duration,28,117,118,36,"");duration.Items.AddRange(new object[]{"5초 테스트","20초","40초"});duration.SelectedIndex=0;
  Add(mode,158,117,250,36,"");mode.Items.AddRange(new object[]{"중앙 집중  ·  최대 720p","자동  ·  최대 1080p","호환  ·  최대 720p"});mode.SelectedIndex=0;
  Add(go,423,110,129,44,"녹화 시작");go.BackColor=gold;go.ForeColor=BackColor;
  Add(end,563,110,88,44,"중지");end.Enabled=false;
  Add(info,26,178,630,40,"준비 완료   ·   영상과 프레임 측정값을 자동 저장합니다.");info.ForeColor=Color.PaleTurquoise;
  Add(stats,26,218,630,112,"목표 60 fps   /   MP4   /   소리 제외\r\n중앙 집중은 게임 창 중앙만 녹화합니다. 전체 창은 자동을 선택하세요.");
  Add(path,26,333,466,82,folder);path.AutoEllipsis=true;
  Add(open,508,336,143,45,"저장 폴더 열기");
  open.Click+=(s,a)=>{try{Directory.CreateDirectory(folder);Process.Start("explorer.exe","\""+folder+"\"");}catch(Exception ex){info.Text=ex.Message;}};
  go.Click+=async(s,a)=>await Start();
  end.Click+=(s,a)=>{end.Enabled=false;current.stop=true;info.Text="중지 후 파일을 정리하고 있습니다.";};
  FormClosing+=(s,a)=>{if(busy){a.Cancel=true;end.PerformClick();}};
 }
 async Task Start(){
  if(busy)return;
  busy=true;go.Enabled=mode.Enabled=duration.Enabled=false;end.Enabled=true;
  current=new Capture();stats.Text="";
  var timer=new System.Windows.Forms.Timer{Interval=200};
  try{
   Directory.CreateDirectory(folder);
   int sec=new[]{5,20,40}[duration.SelectedIndex];
   string dest=Path.Combine(folder,"POE2-"+DateTime.Now.ToString("yyyyMMdd-HHmmss-fff")+".mp4");
   path.Text=dest;
   var h=Find();
   if(h==IntPtr.Zero)throw new Exception("게임 창을 찾지 못했습니다. 게임을 실행한 뒤 창 모드에서 시도하세요.");
   if(h==new IntPtr(-1))throw new Exception("게임 창이 여러 개입니다. 하나만 열어 주세요.");
   if(IsIconic(h))throw new Exception("최소화한 게임 창을 복원하세요.");
   current.crop=mode.SelectedIndex==0;
   current.compat=mode.SelectedIndex==2;
   if(!current.compat)current.compat=await Task.Run(()=>{try{return !GraphicsCaptureSession.IsSupported();}catch(Exception){return true;}});
   if(current.compat){current.crop=false;current.mode="호환 모드";}
   else if(current.crop)current.mode="중앙 집중 v2.1";
   for(int n=3;n>0&&!current.stop;n--){info.Text=current.mode+"  ·  "+n+"초 후 시작";await Task.Delay(1000);}
   if(current.stop){info.Text="녹화 취소";path.Text=folder;return;}
   if(h!=Find()||IsIconic(h))throw new Exception("게임 창이 변경되었습니다. 다시 시작하세요.");
   var clock=new Stopwatch();string detail="";
   timer.Tick+=(s,a)=>{if(!current.stop)info.Text="● 녹화 중   "+detail+"   /   "+clock.Elapsed.TotalSeconds.ToString("F1")+"초   /   "+current.count+"장";};
   current.status=m=>Invoke((Action)(()=>{detail=m;clock.Start();timer.Start();}));
   info.Text="녹화 준비 중";
   await Task.Run(()=>current.Record(h,dest,sec));
   timer.Stop();end.Enabled=false;
   if(current.count<2)throw new Exception("입력 부족 · "+current.note);
   info.Text="MP4 저장 완료   ·   "+current.mode;
   stats.Text=Analysis.Report(dest,current,sec);
  }catch(Exception ex){
   info.Text="완료 확인 실패   ·   "+current.mode;
   stats.Text=ex.Message+" "+current.note+"\r\n게임 창을 복원하고 호환 모드로 테스트하세요.";
  }finally{timer.Stop();timer.Dispose();busy=false;go.Enabled=mode.Enabled=duration.Enabled=true;end.Enabled=false;}
 }
}
