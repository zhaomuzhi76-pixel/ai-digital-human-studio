// frontend-react/src/modules/AiVideoStudio.jsx
import { useEffect, useState, useRef, useCallback } from "react";

/**
 * 🚀 AI Video Studio - 文本/图片生成视频
 * 
 * 功能：
 * 1. 文本生成视频
 * 2. 图片生成视频（参考图+动作描述）
 * 3. 异步任务轮询
 * 4. 视频预览
 */

export default function AiVideoStudio() {

  // =========================
  // State
  // =========================
  const [connection, setConnection] = useState("disconnected");
  const [status, setStatus] = useState("idle");
  
  // 表单状态
  const [prompt, setPrompt] = useState("");
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [duration, setDuration] = useState(5);
  const [resolution, setResolution] = useState("720P");
  const [ratio, setRatio] = useState("16:9");
  
  // 任务状态
  const [taskId, setTaskId] = useState(null);
  const [videoUrl, setVideoUrl] = useState(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [progress, setProgress] = useState("");
  
  // 轮询定时器
  const pollIntervalRef = useRef(null);
  
  // WebSocket
  const wsRef = useRef(null);

  // =========================
  // 清理轮询
  // =========================
  const stopPolling = useCallback(() => {
    if (pollIntervalRef.current) {
      clearInterval(pollIntervalRef.current);
      pollIntervalRef.current = null;
    }
  }, []);

  // =========================
  // 查询任务状态
  // =========================
  const checkTaskStatus = useCallback(async (id) => {
    try {
      const response = await fetch(`http://localhost:8005/api/video/task/${id}`);
      const data = await response.json();
      
      if (data.status === "completed") {
        // 任务完成
        setVideoUrl(data.video_url);
        setIsGenerating(false);
        setProgress("✅ 视频生成完成！");
        stopPolling();
      } else if (data.status === "failed") {
        // 任务失败
        setIsGenerating(false);
        setProgress(`❌ 生成失败: ${data.error || "未知错误"}`);
        stopPolling();
      } else if (data.status === "processing") {
        setProgress("🎬 AI 正在生成视频中...");
      } else if (data.status === "queued") {
        setProgress("⏳ 任务排队中...");
      }
    } catch (error) {
      console.error("查询任务状态失败:", error);
      setProgress("网络错误，请重试");
    }
  }, [stopPolling]);

  // =========================
  // 提交视频生成任务
  // =========================
  const submitTask = async () => {
    if (!prompt.trim()) {
      setProgress("❌ 请输入视频描述");
      return;
    }
    
    setIsGenerating(true);
    setProgress("📤 提交任务中...");
    setVideoUrl(null);
    stopPolling();
    
    try {
      let response;
      
      if (imageFile) {
        // 图片生成视频：需要先上传图片获取URL
        setProgress("📸 上传图片中...");
        
        const formData = new FormData();
        formData.append("image", imageFile);
        
        const uploadRes = await fetch("http://localhost:8005/api/upload/image", {
          method: "POST",
          body: formData
        });
        
        const uploadData = await uploadRes.json();
        if (!uploadData.success) {
          throw new Error("图片上传失败");
        }
        
        const imageUrl = uploadData.image_url;
        
        // 提交图片生成视频任务
        response = await fetch("http://localhost:8005/api/video/image", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            prompt: prompt,
            image_url: imageUrl,
            duration: duration,
            resolution: resolution,
            ratio: ratio
          })
        });
      } else {
        // 文本生成视频
        response = await fetch("http://localhost:8005/api/video/text", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            prompt: prompt,
            duration: duration,
            resolution: resolution,
            ratio: ratio
          })
        });
      }
      
      const data = await response.json();
      
      if (data.success) {
        setTaskId(data.task_id);
        setProgress(`⏳ 任务已提交: ${data.task_id.slice(0, 8)}...`);
        
        // 开始轮询
        pollIntervalRef.current = setInterval(() => {
          checkTaskStatus(data.task_id);
        }, 3000);
      } else {
        throw new Error("提交失败");
      }
    } catch (error) {
      console.error("提交任务失败:", error);
      setProgress(`❌ 提交失败: ${error.message}`);
      setIsGenerating(false);
    }
  };
  
  // =========================
  // 处理图片上传
  // =========================
  const handleImageUpload = (e) => {
    const file = e.target.files[0];
    if (file && (file.type === "image/png" || file.type === "image/jpeg" || file.type === "image/jpg")) {
      setImageFile(file);
      const reader = new FileReader();
      reader.onload = (e) => {
        setImagePreview(e.target.result);
      };
      reader.readAsDataURL(file);
    } else {
      alert("请上传 PNG 或 JPG 格式的图片");
    }
  };
  
  // =========================
  // 删除图片
  // =========================
  const removeImage = () => {
    setImageFile(null);
    setImagePreview(null);
  };
  
  // =========================
  // 重新上传
  // =========================
  const reuploadImage = () => {
    document.getElementById("imageUpload").click();
  };
  
  // =========================
  // 重置所有
  // =========================
  const resetAll = () => {
    setPrompt("");
    setImageFile(null);
    setImagePreview(null);
    setVideoUrl(null);
    setTaskId(null);
    setProgress("");
    setIsGenerating(false);
    stopPolling();
  };
  
  // =========================
  // 清理
  // =========================
  useEffect(() => {
    return () => {
      stopPolling();
    };
  }, [stopPolling]);

  // =========================
  // WebSocket（预留）
  // =========================
  useEffect(() => {
    try {
      const ws = new WebSocket("ws://localhost:8000/ws/ai");
      wsRef.current = ws;

      ws.onopen = () => {
        setConnection("connected");
        setStatus("ready");
      };

      ws.onclose = () => {
        setConnection("disconnected");
        setStatus("offline");
      };

      ws.onerror = () => {
        setConnection("error");
        setStatus("error");
      };

    } catch (e) {
      console.error(e);
    }

    return () => wsRef.current?.close();
  }, []);

  // =========================
  // 🎬 UI
  // =========================
  return (
    <div style={styles.root}>

      {/* =========================
          🧠 HEADER
      ========================= */}
      <div style={styles.header}>
        🎬 AI Video Studio - 文本/图片生成视频

        <div style={styles.status}>
          <span style={{
            width: 8,
            height: 8,
            borderRadius: "50%",
            background: connection === "connected" ? "#00ffcc" : "#ff4d4f",
            display: "inline-block",
            marginRight: 6
          }} />
          {connection} | {status}
        </div>
      </div>

      {/* =========================
          🎬 CONTENT
      ========================= */}
      <div style={styles.content}>
        
        {/* 左侧：输入区域 */}
        <div style={styles.leftPanel}>
          
          {/* 文本描述框 - 大号 */}
          <div style={styles.promptSection}>
            <label style={styles.label}>📝 视频描述</label>
            <textarea
              style={styles.textarea}
              placeholder="描述你想生成的视频内容...
例如：一只可爱的橘猫在阳光下的草地上打滚，周围有蝴蝶飞舞"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              rows={6}
            />
          </div>
          
          {/* 图片上传区域 */}
          <div style={styles.imageSection}>
            <label style={styles.label}>🖼️ 参考图片（可选）</label>
            <div style={styles.imageArea}>
              {imagePreview ? (
                <div style={styles.imagePreviewWrapper}>
                  <img src={imagePreview} alt="预览" style={styles.imagePreview} />
                  <div style={styles.imageActions}>
                    <button style={styles.imageBtn} onClick={removeImage}>🗑️ 删除</button>
                    <button style={styles.imageBtn} onClick={reuploadImage}>🔄 重新上传</button>
                  </div>
                </div>
              ) : (
                <div style={styles.imageUploadBox} onClick={() => document.getElementById("imageUpload").click()}>
                  <div style={styles.uploadIcon}>📸</div>
                  <div>点击上传图片</div>
                  <div style={{ fontSize: 12, color: "#666", marginTop: 8 }}>支持 PNG、JPG 格式</div>
                  <input
                    id="imageUpload"
                    type="file"
                    accept="image/png,image/jpeg,image/jpg"
                    onChange={handleImageUpload}
                    style={{ display: "none" }}
                  />
                </div>
              )}
            </div>
          </div>
          
          {/* 参数配置 */}
          <div style={styles.paramsSection}>
            <div style={styles.paramRow}>
              <label style={styles.label}>⏱️ 时长</label>
              <select style={styles.select} value={duration} onChange={(e) => setDuration(parseInt(e.target.value))}>
                <option value={5}>5 秒</option>
                <option value={10}>10 秒</option>
                <option value={15}>15 秒</option>
              </select>
              
              <label style={styles.label}>📐 分辨率</label>
              <select style={styles.select} value={resolution} onChange={(e) => setResolution(e.target.value)}>
                <option value="720P">720P</option>
                <option value="1080P">1080P</option>
              </select>
              
              <label style={styles.label}>📏 比例</label>
              <select style={styles.select} value={ratio} onChange={(e) => setRatio(e.target.value)}>
                <option value="16:9">16:9（横屏）</option>
                <option value="9:16">9:16（竖屏）</option>
                <option value="1:1">1:1（方形）</option>
              </select>
            </div>
          </div>
          
          {/* 操作按钮 */}
          <div style={styles.actionsSection}>
            <button
              style={{ ...styles.generateBtn, opacity: isGenerating ? 0.6 : 1 }}
              onClick={submitTask}
              disabled={isGenerating}
            >
              {isGenerating ? "🎬 生成中..." : "✨ 生成视频"}
            </button>
            <button style={styles.resetBtn} onClick={resetAll}>
              🗑️ 清空
            </button>
          </div>
          
          {/* 进度状态 */}
          {progress && (
            <div style={styles.progressSection}>
              <div style={styles.progressText}>{progress}</div>
            </div>
          )}
          
        </div>
        
        {/* 右侧：视频预览区域 */}
        <div style={styles.rightPanel}>
          <label style={styles.label}>🎥 生成结果</label>
          <div style={styles.videoArea}>
            {videoUrl ? (
              <video
                src={videoUrl}
                controls
                autoPlay
                style={styles.videoPlayer}
              />
            ) : (
              <div style={styles.videoPlaceholder}>
                <div style={styles.placeholderIcon}>🎬</div>
                <div>等待视频生成...</div>
                <div style={{ fontSize: 12, color: "#666", marginTop: 8 }}>输入描述后点击生成</div>
              </div>
            )}
          </div>
          {taskId && !videoUrl && (
            <div style={styles.taskIdInfo}>
              任务ID: {taskId.slice(0, 8)}...
            </div>
          )}
        </div>
        
      </div>
    </div>
  );
}

/**
 * 🎨 样式
 */
const styles = {
  root: {
    width: "100%",
    height: "100%",
    position: "relative",
    overflow: "hidden",
    background: "#05070d",
    display: "flex",
    flexDirection: "column"
  },
  header: {
    height: 56,
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    padding: "0 16px",
    background: "#0a0f1a",
    borderBottom: "1px solid #111",
    color: "#fff",
    fontSize: 14,
    fontWeight: 600,
    zIndex: 10,
    flexShrink: 0
  },
  status: {
    fontSize: 12,
    color: "#aaa",
    display: "flex",
    alignItems: "center"
  },
  content: {
    flex: 1,
    display: "flex",
    flexDirection: "row",
    padding: "24px",
    gap: "24px",
    overflow: "auto",
    minHeight: 0
  },
  leftPanel: {
    flex: 1,
    display: "flex",
    flexDirection: "column",
    gap: "20px",
    minWidth: 0
  },
  rightPanel: {
    flex: 1,
    display: "flex",
    flexDirection: "column",
    gap: "12px",
    minWidth: 0
  },
  label: {
    color: "#ccc",
    fontSize: 13,
    fontWeight: 500,
    marginBottom: 8,
    display: "block"
  },
  promptSection: {
    background: "#0f1219",
    borderRadius: 12,
    padding: "16px",
    border: "1px solid #1a1f2a"
  },
  textarea: {
    width: "100%",
    background: "#1a1f2a",
    border: "1px solid #2a2f3a",
    borderRadius: 8,
    padding: "12px",
    color: "#fff",
    fontSize: 14,
    resize: "vertical",
    fontFamily: "inherit",
    outline: "none"
  },
  imageSection: {
    background: "#0f1219",
    borderRadius: 12,
    padding: "16px",
    border: "1px solid #1a1f2a"
  },
  imageArea: {
    minHeight: 200
  },
  imageUploadBox: {
    border: "2px dashed #2a2f3a",
    borderRadius: 12,
    padding: "30px",
    textAlign: "center",
    cursor: "pointer",
    color: "#888",
    transition: "border-color 0.2s"
  },
  uploadIcon: {
    fontSize: 48,
    marginBottom: 12
  },
  imagePreviewWrapper: {
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    gap: 12
  },
  imagePreview: {
    maxWidth: "100%",
    maxHeight: 180,
    borderRadius: 8,
    objectFit: "contain"
  },
  imageActions: {
    display: "flex",
    gap: 12
  },
  imageBtn: {
    background: "#1a1f2a",
    border: "1px solid #2a2f3a",
    borderRadius: 6,
    padding: "6px 12px",
    color: "#ccc",
    cursor: "pointer",
    fontSize: 12
  },
  paramsSection: {
    background: "#0f1219",
    borderRadius: 12,
    padding: "16px",
    border: "1px solid #1a1f2a"
  },
  paramRow: {
    display: "flex",
    alignItems: "center",
    gap: 12,
    flexWrap: "wrap"
  },
  select: {
    background: "#1a1f2a",
    border: "1px solid #2a2f3a",
    borderRadius: 6,
    padding: "8px 12px",
    color: "#fff",
    fontSize: 13,
    cursor: "pointer"
  },
  actionsSection: {
    display: "flex",
    gap: 12,
    marginTop: 8
  },
  generateBtn: {
    flex: 1,
    background: "#7c3aed",
    border: "none",
    borderRadius: 8,
    padding: "12px",
    color: "#fff",
    fontSize: 14,
    fontWeight: 600,
    cursor: "pointer",
    transition: "background 0.2s"
  },
  resetBtn: {
    background: "#1a1f2a",
    border: "1px solid #2a2f3a",
    borderRadius: 8,
    padding: "12px 20px",
    color: "#ccc",
    fontSize: 14,
    cursor: "pointer"
  },
  progressSection: {
    background: "#0f1219",
    borderRadius: 8,
    padding: "12px",
    marginTop: 8
  },
  progressText: {
    color: "#00ffcc",
    fontSize: 12,
    textAlign: "center"
  },
  videoArea: {
    background: "#0f1219",
    borderRadius: 12,
    padding: "16px",
    border: "1px solid #1a1f2a",
    minHeight: 300,
    display: "flex",
    alignItems: "center",
    justifyContent: "center"
  },
  videoPlayer: {
    width: "100%",
    borderRadius: 8,
    maxHeight: 400
  },
  videoPlaceholder: {
    textAlign: "center",
    color: "#666",
    padding: "60px 20px"
  },
  placeholderIcon: {
    fontSize: 48,
    marginBottom: 12
  },
  taskIdInfo: {
    fontSize: 11,
    color: "#555",
    textAlign: "center",
    marginTop: 8
  }
};
