import React from "react";

export default function RightPanel() {
  return (
    <div style={styles.panel}>

      <h3>系统控制台</h3>

      <div style={styles.box}>
        ✔ Frontend Ready<br />
        ✔ API Connected<br />
        ✔ GPU Online<br />
        ✔ Multi-Modal Engine
      </div>

      <div style={styles.history}>
        <h4>任务历史</h4>
        <div style={{ color: "#94a3b8" }}>
          No jobs yet...
        </div>
      </div>

    </div>
  );
}

const styles = {
  panel: {
    width: 260,
    background: "#0f172a",
    padding: 16,
    borderLeft: "1px solid #1e293b"
  },

  box: {
    marginTop: 10,
    fontSize: 13,
    lineHeight: 2
  },

  history: {
    marginTop: 20,
    padding: 12,
    background: "#111827",
    borderRadius: 12
  }
};
