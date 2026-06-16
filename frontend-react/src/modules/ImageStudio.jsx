import React, { useState, useRef, useEffect } from "react";

const promptPresets = [
  "动漫风格重绘",
  "电影质感",
  "电商海报风",
  "可爱卡通",
  "吉卜力风格",
];

const normalizeUrl = (url) => {
  if (!url) return "";
  // 如果是相对路径，补全后端地址
  if (url.startsWith("/")) {
    return `http://localhost:8000${url}`;
  }
  return url;
};

export default function ImageStudio() {
  // 单图支持
  const [file, setFile] = useState(null);
  const [fileKey, setFileKey] = useState(Date.now());
  const [preview, setPreview] = useState(null);
  const [previewMode, setPreviewMode] = useState(false);

  // 多图支持
  const [multiFiles, setMultiFiles] = useState([]);
  const [multiPreviews, setMultiPreviews] = useState([]);
  const [hoverIndex, setHoverIndex] = useState(null);

  const [prompt, setPrompt] = useState("");
  const [status, setStatus] = useState("idle");
  const [progress, setProgress] = useState(0);
  const [taskId, setTaskId] = useState(null);

  const [result, setResult] = useState(null);
  const [resultZoom, setResultZoom] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [history, setHistory] = useState([]);

  const [error, setError] = useState(null);
  const [showProgress, setShowProgress] = useState(false);

  const timer = useRef(null);
  const progressTimer = useRef(null);

  // ========== 持久化存储 ==========
  const TASK_KEY = "image_task_state";
  const RESULT_KEY = "image_result";

  const saveTaskState = (tid, prog, stat) => {
    localStorage.setItem(TASK_KEY, JSON.stringify({ taskId: tid, progress: prog, status: stat, timestamp: Date.now() }));
  };
  const loadTaskState = () => {
    const raw = localStorage.getItem(TASK_KEY);
    if (!raw) return null;
    try {
      const d = JSON.parse(raw);
      if (Date.now() - d.timestamp < 86400000) return d;
      else localStorage.removeItem(TASK_KEY);
    } catch (e) {}
    return null;
  };
  const clearTaskState = () => localStorage.removeItem(TASK_KEY);

  const saveResultToStorage = (resultData) => {
    localStorage.setItem(RESULT_KEY, JSON.stringify({ result: resultData, timestamp: Date.now() }));
  };
  const loadResultFromStorage = () => {
    const raw = localStorage.getItem(RESULT_KEY);
    if (!raw) return null;
    try {
      const d = JSON.parse(raw);
      if (Date.now() - d.timestamp < 86400000) return d.result;
      else localStorage.removeItem(RESULT_KEY);
    } catch (e) {}
    return null;
  };
  const clearResultStorage = () => localStorage.removeItem(RESULT_KEY);

  // 重置所有状态
  const resetAll = () => {
    if (timer.current) clearInterval(timer.current);
    if (progressTimer.current) clearInterval(progressTimer.current);
    clearTaskState();
    clearResultStorage();
    setFile(null);
    setPreview(null);
    setMultiFiles([]);
    multiPreviews.forEach(url => URL.revokeObjectURL(url));
    setMultiPreviews([]);
    setResult(null);
    setConfirmed(false);
    setHistory([]);
    setPrompt("");
    setStatus("idle");
    setProgress(0);
    setTaskId(null);
    setShowProgress(false);
    setError(null);
    setFileKey(Date.now());
  };

  // 清理资源
  useEffect(() => {
    return () => {
      if (timer.current) clearInterval(timer.current);
      if (progressTimer.current) clearInterval(progressTimer.current);
      if (preview) URL.revokeObjectURL(preview);
      multiPreviews.forEach(url => URL.revokeObjectURL(url));
    };
  }, [preview, multiPreviews]);

  // 单图上传
  const uploadSingle = (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    resetAll(); // 清空旧状态
    setFile(f);
    setPreview(URL.createObjectURL(f));
  };

  // 添加多图
  const addMultiImages = (e) => {
    const newFiles = Array.from(e.target.files);
    if (newFiles.length === 0) return;
    resetAll(); // 清空旧状态
    const allFiles = [...multiFiles, ...newFiles];
    setMultiFiles(allFiles);
    const newPreviews = allFiles.map(f => URL.createObjectURL(f));
    multiPreviews.forEach(url => URL.revokeObjectURL(url));
    setMultiPreviews(newPreviews);
  };

  const continueAddImages = () => {
    document.getElementById('multiImageInput').click();
  };

  const deleteMultiImage = (index) => {
    const newFiles = [...multiFiles];
    const newPreviews = [...multiPreviews];
    URL.revokeObjectURL(newPreviews[index]);
    newFiles.splice(index, 1);
    newPreviews.splice(index, 1);
    setMultiFiles(newFiles);
    setMultiPreviews(newPreviews);
    setHoverIndex(null);
    if (newFiles.length === 0) {
      setResult(null);
      setConfirmed(false);
    }
  };

  const deleteAllImages = () => {
    resetAll();
  };

  const uploadToBackend = async (uploadFile) => {
    const form = new FormData();
    form.append("file", uploadFile);
    const res = await fetch(`/api/upload`, { method: "POST", body: form });
    if (!res.ok) throw new Error(`上传失败: ${res.statusText}`);
    const data = await res.json();
    if (!data?.url) throw new Error("上传失败: 无 URL 返回");
    return { url: data.url, key: data.filename };
  };

  // 提交任务
  const submit = async () => {
    try {
      const hasImages = file || multiFiles.length > 0;
      if (!hasImages && !result) {
        setError("请先上传图片");
        return;
      }
      setError(null);
      if (timer.current) clearInterval(timer.current);
      if (progressTimer.current) clearInterval(progressTimer.current);
      setStatus("queued");
      setProgress(5);
      setShowProgress(true);

      let imageUrls = [];
      if (result && !confirmed) {
        imageUrls = [result.full];
      } else if (multiFiles.length > 0) {
        const uploadPromises = multiFiles.map(f => uploadToBackend(f));
        const uploadResults = await Promise.all(uploadPromises);
        imageUrls = uploadResults.map(r => r.url);
      } else if (file) {
        const uploadRes = await uploadToBackend(file);
        imageUrls = [uploadRes.url];
      }

      if (imageUrls.length === 0) throw new Error("没有可处理的图片");

      let p = 5;
      setStatus("running");
      progressTimer.current = setInterval(() => {
        p = Math.min(p + Math.random() * 4, 92);
        setProgress(Math.floor(p));
      }, 600);

      const taskType = imageUrls.length === 1 ? "image" : "image_merge";
      const payload = imageUrls.length === 1
        ? { image: imageUrls[0], prompt }
        : { images: imageUrls, prompt };

      const res = await fetch(`/api/task`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ type: taskType, payload }),
      });
      if (!res.ok) throw new Error(`任务提交失败: ${res.statusText}`);
      const data = await res.json();
      if (!data?.task_id) throw new Error("任务提交失败: 无 task_id");
      const tid = data.task_id;
      setTaskId(tid);
      saveTaskState(tid, 20, "running");
      startPolling(tid);
    } catch (e) {
      setStatus("error");
      setError(e?.message || String(e));
      setShowProgress(false);
    }
  };

  const startPolling = (id) => {
    clearInterval(timer.current);
    let count = 0;
    const MAX = 90;
    timer.current = setInterval(async () => {
      try {
        count++;
        if (count > MAX) {
          clearInterval(timer.current);
          clearInterval(progressTimer.current);
          setStatus("error");
          setError("任务超时");
          setShowProgress(false);
          return;
        }
        const res = await fetch(`/api/task/status/${id}`);
        const data = await res.json();
        const done = data?.status === "finished";
        if (!done) {
          if (data?.progress) setProgress(data.progress);
          return;
        }
        clearInterval(timer.current);
        clearInterval(progressTimer.current);
        setProgress(100);
        const taskResult = data?.result?.result || data?.result || {};
        let imageUrl = taskResult.url || taskResult.full || taskResult.image || "";
        if (typeof imageUrl === "object") imageUrl = imageUrl.public_url || imageUrl.static_url || "";
        const fullUrl = normalizeUrl(imageUrl);
        const newResult = { full: fullUrl, preview: fullUrl };
        if (result) setHistory(prev => [...prev, result]);
        setResult(newResult);
        setConfirmed(false);
        setStatus("done");
        setShowProgress(false);
        saveResultToStorage(newResult);
        clearTaskState();
      } catch (e) {
        console.log("轮询异常", e);
      }
    }, 2000);
  };

  const confirmResult = () => { if (result) setConfirmed(true); };
  const continueEdit = () => { if (result) { setConfirmed(false); submit(); } };

  // 修复下载：使用 fetch 获取 blob 并触发下载
  const downloadImage = async () => {
    if (!result?.full) return;
    let url = result.full;
    if (url.startsWith("/")) {
      url = `http://localhost:8000${url}`;
    }
    try {
      const response = await fetch(url);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const blob = await response.blob();
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = `ai_result_${Date.now()}.png`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(blobUrl);
    } catch (err) {
      console.error("下载失败", err);
      alert("下载失败，请尝试右键另存为");
    }
  };

  const restoreHistory = (oldResult) => {
    setResult(oldResult);
    setConfirmed(false);
    setHistory(prev => prev.filter(r => r !== oldResult));
  };

  // 页面加载时恢复最新完成结果或未完成任务
  useEffect(() => {
    // 1. 尝试获取后端最新完成结果
    fetch("/api/latest_completed")
      .then(res => res.json())
      .then(data => {
        if (data.result_url || data.url) {
          const imgUrl = data.result_url || data.url;
          const fullUrl = normalizeUrl(imgUrl);
          setResult({ full: fullUrl, preview: fullUrl });
          setStatus("done");
          setConfirmed(false);
          return;
        }
        // 2. 无完成结果，检查本地存储中的未完成任务
        const savedTask = loadTaskState();
        if (savedTask && savedTask.taskId) {
          setTaskId(savedTask.taskId);
          setProgress(savedTask.progress);
          setStatus("running");
          setShowProgress(true);
          startPolling(savedTask.taskId);
          return;
        }
        // 3. 最后检查本地存储的历史结果
        const savedResult = loadResultFromStorage();
        if (savedResult) {
          setResult(savedResult);
          setStatus("done");
          setConfirmed(false);
        }
      })
      .catch(err => console.error("获取最新结果失败", err));
  }, []);

  return (
    <div style={styles.panel}>
      <h2>AI 修图工作台</h2>

      <input key={fileKey} type="file" onChange={uploadSingle} accept="image/*" />
      <div style={{ fontSize: 12, color: "#666", marginTop: 5 }}>支持单图修图</div>

      <div style={{ marginTop: 15 }}>
        <div style={{ fontSize: 12, color: "#666", marginBottom: 5 }}>多图融合（可多次点击添加多张图片）</div>
        <input id="multiImageInput" type="file" multiple onChange={addMultiImages} accept="image/*" style={{ display: 'none' }} />
        <button onClick={continueAddImages} style={styles.addImagesBtn}>📷 添加图片</button>
      </div>

      {preview && (
        <div>
          <img src={preview} style={styles.thumb} onClick={() => setPreviewMode(true)} alt="预览" />
          {previewMode && (
            <div style={styles.fullWrap} onClick={() => setPreviewMode(false)}>
              <img src={preview} style={styles.full} alt="预览" />
            </div>
          )}
          <button onClick={deleteAllImages}>删除图片</button>
        </div>
      )}

      {multiPreviews.length > 0 && (
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "center", gap: 15, marginTop: 15 }}>
          {multiPreviews.map((src, idx) => (
            <div key={idx} style={styles.imageContainer} onMouseEnter={() => setHoverIndex(idx)} onMouseLeave={() => setHoverIndex(null)}>
              <img src={src} style={styles.thumb} alt={`预览${idx + 1}`} />
              {hoverIndex === idx && (
                <button style={styles.deleteBtn} onClick={() => deleteMultiImage(idx)} title="删除这张图片">✕</button>
              )}
            </div>
          ))}
          {multiPreviews.length > 0 && (
            <button onClick={deleteAllImages} style={styles.deleteAllBtn}>删除全部</button>
          )}
        </div>
      )}

      {result && (
        <div>
          <div style={{ marginTop: 15, fontSize: 14, color: confirmed ? "#4caf50" : "#ff9800" }}>
            {confirmed ? "✅ 已确认" : "🎨 生成结果"}
          </div>
          <img src={result.preview} style={styles.thumb} onClick={() => setResultZoom(!resultZoom)} alt="结果" />
          {resultZoom && (
            <div style={styles.fullWrap} onClick={() => setResultZoom(false)}>
              <img src={result.full} style={styles.full} alt="结果" />
            </div>
          )}
          <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
            {!confirmed && (
              <>
                <button onClick={confirmResult} style={styles.confirmBtn}>✅ 确认效果</button>
                <button onClick={continueEdit} style={styles.continueBtn}>🔄 继续修改</button>
              </>
            )}
            {confirmed && (
              <>
                <button onClick={downloadImage} style={styles.downloadBtn}>📥 下载高清图片</button>
                <button onClick={continueEdit} style={styles.continueBtn}>🔄 继续修改</button>
              </>
            )}
            <button onClick={resetAll} style={styles.resetBtn}>➕ 开始新任务</button>
          </div>
        </div>
      )}

      {history.length > 0 && (
        <div style={{ marginTop: 20, paddingTop: 15, borderTop: "1px solid #ccc" }}>
          <div>历史记录</div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 10, justifyContent: "center", marginTop: 10 }}>
            {history.map((item, idx) => (
              <img key={idx} src={item.preview} style={{ width: 80, height: 80, objectFit: "cover", borderRadius: 8, cursor: "pointer", border: "1px solid #ccc" }} onClick={() => restoreHistory(item)} title={`恢复第${idx + 1}版`} alt={`历史${idx + 1}`} />
            ))}
          </div>
        </div>
      )}

      <div style={styles.promptWrapper}>
        <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} style={styles.promptBox} placeholder="输入你的提示词..." />
      </div>

      {promptPresets.map((p) => (
        <button key={p} onClick={() => setPrompt(p)}>{p}</button>
      ))}

      <button onClick={submit} disabled={status === "running"} style={{ marginTop: 10 }}>🚀 生成</button>

      {showProgress && (
        <div style={styles.progressContainer}>
          <div style={{ ...styles.progressBar, width: `${progress}%` }} />
        </div>
      )}

      <div style={styles.statusText}>
        {status} {error && <span style={{ color: "red" }}> | {error}</span>}
      </div>
    </div>
  );
}

const styles = {
  panel: { padding: 20, textAlign: "center" },
  thumb: { width: 150, height: 150, objectFit: "cover", cursor: "pointer", margin: 10, borderRadius: 8 },
  fullWrap: { position: "fixed", top: 0, left: 0, width: "100vw", height: "100vh", background: "rgba(0,0,0,0.8)", display: "flex", justifyContent: "center", alignItems: "center", zIndex: 999 },
  full: { maxWidth: "90%", maxHeight: "90%", borderRadius: 8 },
  promptWrapper: { display: "flex", justifyContent: "center", margin: "15px 0" },
  promptBox: { width: "70%", height: 120, fontSize: 18, padding: 10, borderRadius: 8, border: "1px solid #ccc", resize: "none" },
  progressContainer: { height: 12, width: "100%", background: "#e0e0e0", borderRadius: 6, marginTop: 10, overflow: "hidden" },
  progressBar: { height: "100%", background: "linear-gradient(90deg, #4caf50, #8bc34a, #cddc39)", transition: "width 0.3s ease", borderRadius: 6 },
  statusText: { marginTop: 10, fontSize: 14 },
  confirmBtn: { padding: "6px 16px", background: "#4caf50", color: "white", border: "none", borderRadius: 5, cursor: "pointer" },
  continueBtn: { padding: "6px 16px", background: "#ff9800", color: "white", border: "none", borderRadius: 5, cursor: "pointer" },
  downloadBtn: { padding: "6px 16px", background: "#2196f3", color: "white", border: "none", borderRadius: 5, cursor: "pointer" },
  resetBtn: { padding: "6px 16px", background: "#9e9e9e", color: "white", border: "none", borderRadius: 5, cursor: "pointer" },
  addImagesBtn: { padding: "8px 20px", background: "#2196f3", color: "white", border: "none", borderRadius: 5, cursor: "pointer", fontSize: 14 },
  imageContainer: { position: "relative", display: "inline-block" },
  deleteBtn: { position: "absolute", top: 5, right: 5, width: 28, height: 28, borderRadius: "50%", background: "#f44336", color: "white", border: "none", cursor: "pointer", fontSize: 18, display: "flex", alignItems: "center", justifyContent: "center", fontWeight: "bold", zIndex: 10 },
  deleteAllBtn: { padding: "5px 15px", background: "#f44336", color: "white", border: "none", borderRadius: 5, cursor: "pointer", marginLeft: 10 },
};
