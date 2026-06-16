// src/components/Dashboard.js
import React, { useState, useEffect } from 'react';

const Dashboard = () => {
  const [metrics, setMetrics] = useState(null);

  // 定时请求 /metrics 接口
  useEffect(() => {
    const fetchMetrics = async () => {
      try {
        const response = await fetch("/metrics");
        const data = await response.json();
        setMetrics(data); // 更新状态
      } catch (error) {
        console.error("Error fetching metrics:", error);
      }
    };

    fetchMetrics(); // 初始化请求
    const interval = setInterval(fetchMetrics, 5000); // 每5秒请求一次

    return () => clearInterval(interval); // 组件卸载时清除定时器
  }, []);

  if (!metrics) {
    return <div>加载中...</div>; // 数据加载中
  }

  return (
    <div className="dashboard">
      <h1>系统监控面板</h1>

      {/* 显示队列长度 */}
      <div className="metrics-section">
        <h2>队列长度</h2>
        <pre>{JSON.stringify(metrics.queue_lengths, null, 2)}</pre>
      </div>

      {/* 显示工作节点状态 */}
      <div className="metrics-section">
        <h2>工作节点状态</h2>
        <pre>{JSON.stringify(metrics.worker_status, null, 2)}</pre>
      </div>

      {/* 显示GPU状态 */}
      <div className="metrics-section">
        <h2>GPU 状态</h2>
        <pre>{JSON.stringify(metrics.gpu_status, null, 2)}</pre>
      </div>

      {/* 显示请求吞吐量 */}
      <div className="metrics-section">
        <h2>请求吞吐量</h2>
        <pre>{JSON.stringify(metrics.request_throughput, null, 2)}</pre>
      </div>
    </div>
  );
};

export default Dashboard;
