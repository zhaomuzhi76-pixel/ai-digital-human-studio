import React, { useState, useRef, useEffect } from "react";

export default function VideoTranslator() {
  // 视频输入
  const [videoFile, setVideoFile] = useState(null);
  const [videoPreview, setVideoPreview] = useState(null);
  const [videoUrlInput, setVideoUrlInput] = useState("");
  const [loadingUrl, setLoadingUrl] = useState(false);

  // 任务状态
  const [isProcessing, setIsProcessing] = useState(false);
  const [progress, setProgress] = useState(0);
  const [status, setStatus] = useState("待命");
  const [taskId, setTaskId] = useState(null);
  const [resultVideoUrl, setResultVideoUrl] = useState(null);
  const [originalText, setOriginalText] = useState("");
  const [translatedText, setTranslatedText] = useState("");

  // 配置
  const [sourceLang, setSourceLang] = useState("auto");
  const [enableSubtitle, setEnableSubtitle] = useState(false);
  const [subtitleLang, setSubtitleLang] = useState("zh-CN");
  const [subtitleType, setSubtitleType] = useState("translated");
  const [enableDubbing, setEnableDubbing] = useState(false);
  const [dubbingLang, setDubbingLang] = useState("zh-CN");
  const [speakerVoice, setSpeakerVoice] = useState("zh-CN-XiaoxiaoNeural");

  const videoInputRef = useRef(null);
  const pollIntervalRef = useRef(null);

  const languages = [
    { code: "auto", name: "自动检测" }, { code: "zh-CN", name: "中文" },
    { code: "en", name: "英语" }, { code: "ja", name: "日语" },
    { code: "ko", name: "韩语" }, { code: "fr", name: "法语" },
    { code: "de", name: "德语" }, { code: "es", name: "西班牙语" },
    { code: "ru", name: "俄语" }, { code: "it", name: "意大利语" },
    { code: "pt", name: "葡萄牙语" }, { code: "ar", name: "阿拉伯语" },
    { code: "th", name: "泰语" }, { code: "vi", name: "越南语" }
  ];
  const voiceMap = { "zh-CN":"zh-CN-XiaoxiaoNeural","en":"en-US-JennyNeural","ja":"ja-JP-NanamiNeural","ko":"ko-KR-SunHiNeural" };
  useEffect(() => { if (voiceMap[dubbingLang]) setSpeakerVoice(voiceMap[dubbingLang]); }, [dubbingLang]);

  // ========== 本地存储（后备） ==========
  const TASK_KEY = "video_task_state";
  const RESULT_KEY = "video_result";

  const saveTaskState = (tid, prog, stat) => {
    localStorage.setItem(TASK_KEY, JSON.stringify({ taskId: tid, progress: prog, status: stat, timestamp: Date.now() }));
  };
  const loadTaskState = () => {
    const raw = localStorage.getItem(TASK_KEY);
    if (!raw) return null;
    try { const d = JSON.parse(raw); if (Date.now() - d.timestamp < 86400000) return d; else localStorage.removeItem(TASK_KEY); } catch(e) {}
    return null;
  };
  const clearTaskState = () => localStorage.removeItem(TASK_KEY);

  const saveResult = (url, orig, trans) => {
    localStorage.setItem(RESULT_KEY, JSON.stringify({ url, orig, trans, time: Date.now() }));
  };
  const loadResult = () => {
    const raw = localStorage.getItem(RESULT_KEY);
    if (!raw) return null;
    try { const d = JSON.parse(raw); if (Date.now() - d.time < 86400000) return d; else localStorage.removeItem(RESULT_KEY); } catch(e) {}
    return null;
  };
  const clearResult = () => localStorage.removeItem(RESULT_KEY);

  // 彻底重置（停止轮询、清除本地存储、重置状态）
  const fullReset = () => {
    if (pollIntervalRef.current) {
      clearInterval(pollIntervalRef.current);
      pollIntervalRef.current = null;
    }
    clearTaskState();
    clearResult();
    setVideoFile(null);
    setVideoPreview(null);
    setResultVideoUrl(null);
    setOriginalText("");
    setTranslatedText("");
    setStatus("待命");
    setProgress(0);
    setTaskId(null);
    setIsProcessing(false);
    if (videoInputRef.current) videoInputRef.current.value = "";
  };

  // ========== 后端交互 ==========
  const fetchTaskStatus = async (tid) => {
    try {
      const res = await fetch(`http://localhost:8006/api/long_video_status/${tid}`);
      const data = await res.json();
      if (data.status === "completed") {
        const videoPath = data.video_url || (data.final_video ? `/static/ai_video/${data.final_video.split('/').pop()}` : null);
        const fullUrl = videoPath ? (videoPath.startsWith('http') ? videoPath : `http://localhost:8006${videoPath}`) : null;
        const original = data.results?.map(r => r.original).join(" ") || "";
        const translated = data.results?.map(r => r.translated).join(" ") || "";
        setResultVideoUrl(fullUrl);
        setOriginalText(original);
        setTranslatedText(translated);
        setProgress(100);
        setStatus("处理完成");
        setIsProcessing(false);
        saveResult(fullUrl, original, translated);
        clearTaskState();
        if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
        return true;
      } else if (data.status === "failed") {
        setStatus("处理失败");
        alert("处理失败: " + (data.error || "未知错误"));
        setIsProcessing(false);
        fullReset();
        return false;
      } else {
        const newProgress = data.progress || 50;
        setProgress(newProgress);
        setStatus("处理中");
        setIsProcessing(true);
        saveTaskState(tid, newProgress, "processing");
        return false;
      }
    } catch(e) { console.error(e); return false; }
  };

  const startPolling = (tid) => {
    if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
    pollIntervalRef.current = setInterval(async () => {
      const done = await fetchTaskStatus(tid);
      if (done) clearInterval(pollIntervalRef.current);
    }, 2000);
  };

  // 从后端恢复当前任务（刷新/切换模块后调用）
  const recoverFromBackend = async () => {
    try {
      const res = await fetch("http://localhost:8006/api/current_task");
      const data = await res.json();
      if (data.has_task && data.task_id) {
        const tid = data.task_id;
        const taskStatus = data.status;
        if (taskStatus.status === "completed") {
          // 已完成：直接展示结果
          const videoPath = taskStatus.video_url || (taskStatus.final_video ? `/static/ai_video/${taskStatus.final_video.split('/').pop()}` : null);
          const fullUrl = videoPath ? (videoPath.startsWith('http') ? videoPath : `http://localhost:8006${videoPath}`) : null;
          const original = taskStatus.results?.map(r => r.original).join(" ") || "";
          const translated = taskStatus.results?.map(r => r.translated).join(" ") || "";
          setResultVideoUrl(fullUrl);
          setOriginalText(original);
          setTranslatedText(translated);
          setProgress(100);
          setStatus("处理完成");
          setIsProcessing(false);
          saveResult(fullUrl, original, translated);
          clearTaskState();
          return;
        } else if (taskStatus.status === "failed") {
          setStatus("处理失败");
          setIsProcessing(false);
          return;
        } else {
          // 进行中或排队中
          setTaskId(tid);
          const prog = taskStatus.progress || 0;
          setProgress(prog);
          setStatus(taskStatus.status === "queued" ? "排队中" : "处理中");
          setIsProcessing(true);
          saveTaskState(tid, prog, "processing");
          startPolling(tid);
        }
      } else {
        // 后端无活跃任务，尝试从本地存储恢复旧结果
        const savedResult = loadResult();
        if (savedResult && savedResult.url) {
          setResultVideoUrl(savedResult.url);
          setOriginalText(savedResult.orig || "");
          setTranslatedText(savedResult.trans || "");
          setStatus("处理完成");
          return;
        }
        // 最后尝试本地存储的任务（兜底，一般不需要）
        const savedTask = loadTaskState();
        if (savedTask && savedTask.taskId) {
          setTaskId(savedTask.taskId);
          setProgress(savedTask.progress);
          setStatus(savedTask.status);
          setIsProcessing(true);
          startPolling(savedTask.taskId);
        }
      }
    } catch(e) {
      console.error("恢复任务失败:", e);
      // 降级到 localStorage
      const savedResult = loadResult();
      if (savedResult && savedResult.url) {
        setResultVideoUrl(savedResult.url);
        setOriginalText(savedResult.orig || "");
        setTranslatedText(savedResult.trans || "");
        setStatus("处理完成");
      } else {
        const savedTask = loadTaskState();
        if (savedTask && savedTask.taskId) {
          setTaskId(savedTask.taskId);
          setProgress(savedTask.progress);
          setStatus(savedTask.status);
          setIsProcessing(true);
          startPolling(savedTask.taskId);
        }
      }
    }
  };

  // 组件挂载时恢复任务（支持页面刷新、切换模块后重新加载）
  useEffect(() => {
    recoverFromBackend();
    return () => {
      // 组件卸载时清除轮询，但不清除后端任务状态，下次挂载会恢复
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
    };
  }, []); // 空依赖，确保只在挂载时执行一次

  // ========== 用户操作 ==========
  const uploadVideo = (e) => {
    const file = e.target.files[0];
    if (!file || !file.type.startsWith("video/")) return alert("请上传视频文件");
    fullReset(); // 清空所有旧状态和存储
    setVideoFile(file);
    setVideoPreview(URL.createObjectURL(file));
  };

  const removeVideo = () => fullReset();
  const resetAndReselect = () => fullReset();

  const handleLoadUrl = async () => {
    if (!videoUrlInput.trim()) return alert("请输入链接");
    setLoadingUrl(true);
    fullReset();
    setStatus("处理URL中");
    setProgress(10);
    const finalLang = enableDubbing ? dubbingLang : subtitleLang;
    const fd = new FormData();
    fd.append("video_url", videoUrlInput);
    fd.append("target_lang", finalLang);
    fd.append("source_lang", sourceLang);
    fd.append("generate_subtitle", enableSubtitle ? "true" : "false");
    fd.append("generate_dubbing", enableDubbing ? "true" : "false");
    if (enableDubbing) fd.append("speaker_id", speakerVoice);
    if (enableSubtitle) fd.append("subtitle_type", subtitleType);
    try {
      const res = await fetch("http://localhost:8006/api/process_long_video", { method: "POST", body: fd });
      const data = await res.json();
      if (data.success && data.task_id) {
        setTaskId(data.task_id);
        setStatus("排队中");
        setProgress(20);
        setIsProcessing(true);
        saveTaskState(data.task_id, 20, "processing");
        startPolling(data.task_id);
      } else throw new Error(data.detail);
    } catch(e) { alert("提交失败"); setStatus("失败"); }
    finally { setLoadingUrl(false); }
  };

  const processVideo = async () => {
    if (!videoFile) return alert("请先上传视频");
    if (!enableSubtitle && !enableDubbing) return alert("请至少选择一项");
    setIsProcessing(true); setStatus("提交中"); setProgress(10);
    const finalLang = enableDubbing ? dubbingLang : subtitleLang;
    const fd = new FormData();
    fd.append("file", videoFile);
    fd.append("target_lang", finalLang);
    fd.append("source_lang", sourceLang);
    fd.append("generate_subtitle", enableSubtitle ? "true" : "false");
    fd.append("generate_dubbing", enableDubbing ? "true" : "false");
    if (enableDubbing) fd.append("speaker_id", speakerVoice);
    if (enableSubtitle) fd.append("subtitle_type", subtitleType);
    try {
      const res = await fetch("http://localhost:8006/api/process_long_video", { method: "POST", body: fd });
      const data = await res.json();
      if (data.success && data.task_id) {
        setTaskId(data.task_id);
        setStatus("排队中");
        setProgress(20);
        saveTaskState(data.task_id, 20, "processing");
        startPolling(data.task_id);
      } else throw new Error(data.detail);
    } catch(e) { alert("提交失败"); setIsProcessing(false); }
  };

  const downloadVideo = () => {
    if (resultVideoUrl) {
      const a = document.createElement("a");
      a.href = resultVideoUrl;
      a.download = `translated_${Date.now()}.mp4`;
      a.click();
    }
  };

  // ========== 渲染 ==========
  return (
    <div style={{ maxWidth:1400, margin:"0 auto", padding:24, background:"#0f172a", color:"#fff" }}>
      <div style={{ textAlign:"center", marginBottom:32 }}>
        <h1 style={{ fontSize:28, background:"linear-gradient(135deg,#667eea,#764ba2)", WebkitBackgroundClip:"text", WebkitTextFillColor:"transparent" }}>🎬 AI 视频翻译器</h1>
        <p style={{ color:"#94a3b8" }}>视频语音识别 + 字幕翻译 + 智能配音</p>
      </div>
      <div style={{ display:"grid", gridTemplateColumns:"repeat(auto-fit,minmax(400px,1fr))", gap:24 }}>
        {/* 左侧：视频输入 */}
        <div style={{ background:"#1e293b", borderRadius:16, padding:24 }}>
          <h3>📹 视频输入</h3>
          <div style={{ marginBottom:20 }}>
            <label>上传本地视频</label>
            {!videoPreview ? (
              <div onClick={()=>videoInputRef.current?.click()} style={{ border:"2px dashed #475569", borderRadius:12, padding:40, textAlign:"center", cursor:"pointer" }}>
                <div style={{ fontSize:48 }}>📁</div>
                <div>点击或拖拽上传视频</div>
                <div style={{ fontSize:12, color:"#64748b" }}>支持 MP4, MOV, AVI, MKV</div>
              </div>
            ) : (
              <div><video controls src={videoPreview} style={{ width:"100%", borderRadius:8, marginBottom:12 }} /><button onClick={removeVideo} style={{ width:"100%", padding:10, background:"#dc2626", border:"none", borderRadius:8, color:"#fff", cursor:"pointer" }}>🗑️ 删除视频</button></div>
            )}
            <input ref={videoInputRef} type="file" accept="video/*" onChange={uploadVideo} style={{ display:"none" }} />
          </div>
          <div style={{ textAlign:"center", margin:"20px 0", color:"#94a3b8" }}>或</div>
          <div>
            <label>输入视频链接</label>
            <input type="text" placeholder="https://example.com/video.mp4" value={videoUrlInput} onChange={e=>setVideoUrlInput(e.target.value)} style={{ width:"100%", padding:10, background:"#0f172a", border:"1px solid #334155", borderRadius:8, color:"#fff", marginBottom:8 }} disabled={loadingUrl} />
            <button onClick={handleLoadUrl} disabled={loadingUrl} style={{ width:"100%", padding:10, background:"#3b82f6", border:"none", borderRadius:8, color:"#fff", cursor:"pointer" }}>{loadingUrl?"加载中...":"加载视频链接"}</button>
          </div>
        </div>
        {/* 右侧：翻译设置 */}
        <div style={{ background:"#1e293b", borderRadius:16, padding:24 }}>
          <h3>⚙️ 翻译设置</h3>
          <div><label>源语言</label><select value={sourceLang} onChange={e=>setSourceLang(e.target.value)} style={{ width:"100%", padding:10, background:"#0f172a", border:"1px solid #334155", borderRadius:8, color:"#fff" }}>{languages.map(l=><option key={l.code}>{l.name}</option>)}</select></div>
          <div style={{ margin:"20px 0", height:1, background:"#334155" }} />
          <div><label style={{ display:"flex", alignItems:"center", gap:8 }}><input type="checkbox" checked={enableSubtitle} onChange={e=>setEnableSubtitle(e.target.checked)} /> 添加字幕</label>{enableSubtitle && <div style={{ display:"flex", gap:12, marginTop:8 }}><select value={subtitleLang} onChange={e=>setSubtitleLang(e.target.value)} style={{ flex:1, padding:10, background:"#0f172a", border:"1px solid #334155", borderRadius:8, color:"#fff" }}>{languages.filter(l=>l.code!=="auto").map(l=><option key={l.code}>{l.name}</option>)}</select><select value={subtitleType} onChange={e=>setSubtitleType(e.target.value)} style={{ flex:1, padding:10, background:"#0f172a", border:"1px solid #334155", borderRadius:8, color:"#fff" }}><option value="translated">仅翻译字幕</option><option value="bilingual">双语字幕</option></select></div>}</div>
          <div><label style={{ display:"flex", alignItems:"center", gap:8 }}><input type="checkbox" checked={enableDubbing} onChange={e=>setEnableDubbing(e.target.checked)} /> 生成配音</label>{enableDubbing && <><select value={dubbingLang} onChange={e=>setDubbingLang(e.target.value)} style={{ width:"100%", marginTop:8, padding:10, background:"#0f172a", border:"1px solid #334155", borderRadius:8, color:"#fff" }}>{languages.filter(l=>l.code!=="auto").map(l=><option key={l.code}>{l.name}</option>)}</select><div style={{ fontSize:12, color:"#94a3b8", marginTop:4 }}>默认语音: {voiceMap[dubbingLang]||"自动匹配"}</div></>}</div>
          <button onClick={videoFile?processVideo:()=>alert("请先上传视频或填写链接")} style={{ width:"100%", marginTop:20, padding:12, background:"linear-gradient(135deg,#667eea,#764ba2)", border:"none", borderRadius:8, color:"#fff", fontWeight:"bold", cursor:"pointer" }} disabled={isProcessing || (!videoFile && !videoUrlInput)}>{isProcessing?"处理中...":"🚀 开始翻译"}</button>
          {(videoFile || videoUrlInput) && !isProcessing && <button onClick={resetAndReselect} style={{ width:"100%", marginTop:12, padding:10, background:"#475569", border:"none", borderRadius:8, color:"#fff", cursor:"pointer" }}>🔄 重新选择</button>}
        </div>
      </div>
      {/* 下方状态区域 */}
      {(isProcessing || resultVideoUrl || originalText || translatedText) && (
        <div style={{ background:"#1e293b", borderRadius:16, padding:24, marginTop:24 }}>
          {isProcessing && (
            <div>
              <div style={{ display:"flex", justifyContent:"space-between", marginBottom:8 }}><span>⏳ {status}</span><span>{progress}%</span></div>
              <div style={{ height:8, background:"#334155", borderRadius:4, overflow:"hidden" }}><div style={{ width:`${progress}%`, height:"100%", background:"#667eea", transition:"width 0.3s" }} /></div>
              <button onClick={fullReset} style={{ marginTop:12, padding:"6px 12px", background:"#dc2626", border:"none", borderRadius:6, color:"#fff", cursor:"pointer" }}>取消任务</button>
            </div>
          )}
          {(originalText || translatedText) && !resultVideoUrl && (
            <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:20 }}>
              <div><h4>📝 原始文字</h4><div style={{ background:"#0f172a", padding:16, borderRadius:8, maxHeight:200, overflow:"auto" }}>{originalText||"等待识别..."}</div></div>
              <div><h4>🌐 翻译文字</h4><div style={{ background:"#0f172a", padding:16, borderRadius:8, maxHeight:200, overflow:"auto" }}>{translatedText||"等待翻译..."}</div></div>
            </div>
          )}
          {resultVideoUrl && (
            <div style={{ textAlign:"center" }}>
              <div style={{ fontSize:18, marginBottom:16, color:"#10b981" }}>✅ 翻译已完成</div>
              <video controls src={resultVideoUrl} style={{ width:"100%", maxWidth:600, borderRadius:12 }} />
              <div style={{ marginTop:16, display:"flex", gap:12, justifyContent:"center" }}>
                <button onClick={downloadVideo} style={{ padding:"10px 24px", background:"#10b981", border:"none", borderRadius:8, color:"#fff", cursor:"pointer" }}>⬇️ 下载视频</button>
                <button onClick={resetAndReselect} style={{ padding:"10px 24px", background:"#3b82f6", border:"none", borderRadius:8, color:"#fff", cursor:"pointer" }}>🎬 处理新视频</button>
                <button onClick={()=>{ clearResult(); fullReset(); }} style={{ padding:"10px 24px", background:"#475569", border:"none", borderRadius:8, color:"#fff", cursor:"pointer" }}>🗑️ 清除历史</button>
              </div>
              {(originalText || translatedText) && <div style={{ marginTop:20, textAlign:"left", background:"#0f172a", padding:16, borderRadius:8 }}><strong>原文：</strong><br />{originalText}<hr /><strong>译文：</strong><br />{translatedText}</div>}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
