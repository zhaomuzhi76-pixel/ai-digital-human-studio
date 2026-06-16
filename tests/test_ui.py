<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <title>AI 修图测试</title>
</head>
<body>

<h2>AI 修图 Demo</h2>

<input type="file" id="file"><br><br>
<input type="text" id="prompt" placeholder="输入提示词"><br><br>

<button onclick="upload()">开始修图</button>

<h3>结果：</h3>
<img id="result" width="400"/>

<script>
async function upload() {
    const file = document.getElementById("file").files[0];
    const prompt = document.getElementById("prompt").value;

    let formData = new FormData();
    formData.append("file", file);
    formData.append("prompt", prompt);

    const res = await fetch("http://127.0.0.1:8000/api/image/edit", {
        method: "POST",
        body: formData
    });

    const data = await res.json();

    if (data.success) {
        document.getElementById("result").src =
            "http://127.0.0.1:8000" + data.url;
    } else {
        alert("失败: " + JSON.stringify(data));
    }
}
</script>

</body>
</html>
