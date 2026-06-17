function $(id) {
  return document.getElementById(id);
}

function setText(id, text) {
  var el = $(id);
  if (el) el.textContent = text;
}

function jsonPretty(obj) {
  try {
    return JSON.stringify(obj, null, 2);
  } catch (e) {
    return String(obj);
  }
}

async function postJson(url, payload) {
  var resp = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  var text = await resp.text();
  var data;
  try { data = JSON.parse(text); } catch (e) { data = text; }
  if (!resp.ok) throw new Error(typeof data === "string" ? data : jsonPretty(data));
  return data;
}

async function getJson(url) {
  var resp = await fetch(url, { method: "GET" });
  var text = await resp.text();
  var data;
  try { data = JSON.parse(text); } catch (e) { data = text; }
  if (!resp.ok) throw new Error(typeof data === "string" ? data : jsonPretty(data));
  return data;
}

function downloadJson(filename, data) {
  var blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json;charset=utf-8" });
  var url = URL.createObjectURL(blob);
  var a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/* ---------- 初始化 ---------- */
function setupInit() {
  $("btnInit").addEventListener("click", async function () {
    setText("initStatus", "执行中…");
    setText("initOut", "");
    this.disabled = true;
    try {
      var res = await postJson("/admin/init_sample_data", {});
      setText("initOut", jsonPretty(res));
      setText("initStatus", "完成");
    } catch (e) {
      setText("initStatus", String(e.message || e));
    } finally {
      this.disabled = false;
    }
  });
}

/* ---------- 历史 ---------- */
function setupHistory() {
  $("btnHistory").addEventListener("click", async function () {
    var phone = $("histPhone").value.trim();
    var limit = $("histLimit").value.trim() || "50";
    if (!phone) {
      setText("histStatus", "请输入手机号");
      return;
    }
    setText("histStatus", "请求中…");
    this.disabled = true;
    try {
      var res = await getJson("/chat/history?phone_number=" + encodeURIComponent(phone) + "&limit=" + encodeURIComponent(limit));
      setText("histOut", jsonPretty(res));
      setText("histStatus", "完成");
    } catch (e) {
      setText("histOut", "");
      setText("histStatus", String(e.message || e));
    } finally {
      this.disabled = false;
    }
  });
}

/* ---------- 向量库 upsert ---------- */
function setupUpsert() {
  $("btnUpsert").addEventListener("click", async function () {
    var collection_name = $("vsCollection").value;
    var id = $("vsId").value.trim();
    var title = $("vsTitle").value.trim();
    var text = $("vsText").value.trim();
    if (!id || !text) {
      setText("vsStatus", "请填写文档 ID 与正文");
      return;
    }
    setText("vsStatus", "写入中…");
    this.disabled = true;
    try {
      var res = await postJson("/vector/upsert", {
        collection_name: collection_name,
        documents: [{ id: id, text: text, metadata: title ? { title: title } : {} }],
      });
      setText("vsOut", jsonPretty(res));
      setText("vsStatus", "完成");
    } catch (e) {
      setText("vsOut", "");
      setText("vsStatus", String(e.message || e));
    } finally {
      this.disabled = false;
    }
  });
}

/* ---------- 向量库导出 ---------- */
function setupExport() {
  $("btnExport").addEventListener("click", async function () {
    var collection_name = $("exportCollection").value;
    var limit = $("exportLimit").value.trim() || "200";
    var offset = $("exportOffset").value.trim() || "0";
    setText("exportStatus", "导出中…");
    setText("exportOut", "");
    this.disabled = true;
    try {
      var res = await getJson(
        "/vector/export?collection_name=" + encodeURIComponent(collection_name) +
        "&limit=" + encodeURIComponent(limit) +
        "&offset=" + encodeURIComponent(offset)
      );
      setText("exportOut", jsonPretty(res));
      var ts = new Date().toISOString().replaceAll(":", "-");
      downloadJson("chroma-" + collection_name + "-" + ts + ".json", res);
      setText("exportStatus", "完成");
    } catch (e) {
      setText("exportStatus", String(e.message || e));
    } finally {
      this.disabled = false;
    }
  });

  $("btnExportShow").addEventListener("click", async function () {
    var collection_name = $("exportCollection").value;
    var limit = $("exportLimit").value.trim() || "200";
    var offset = $("exportOffset").value.trim() || "0";
    setText("exportStatus", "查询中…");
    setText("exportOut", "");
    this.disabled = true;
    try {
      var res = await getJson(
        "/vector/export?collection_name=" + encodeURIComponent(collection_name) +
        "&limit=" + encodeURIComponent(limit) +
        "&offset=" + encodeURIComponent(offset)
      );
      setText("exportOut", jsonPretty(res));
      setText("exportStatus", "完成（未下载，直接展示在下方）");
    } catch (e) {
      setText("exportStatus", String(e.message || e));
    } finally {
      this.disabled = false;
    }
  });
}

/* ---------- SQL Agent ---------- */
function setupSql() {
  $("btnSql").addEventListener("click", async function () {
    var question = $("sqlQ").value.trim();
    if (!question) {
      setText("sqlStatus", "请输入问题");
      return;
    }
    setText("sqlStatus", "请求中…");
    this.disabled = true;
    try {
      var res = await postJson("/sql/ask", { question: question });
      setText("sqlOut", typeof res === "string" ? res : jsonPretty(res));
      setText("sqlStatus", "完成");
    } catch (e) {
      setText("sqlOut", "");
      setText("sqlStatus", String(e.message || e));
    } finally {
      this.disabled = false;
    }
  });
}

window.addEventListener("DOMContentLoaded", function () {
  setupInit();
  setupHistory();
  setupUpsert();
  setupExport();
  setupSql();
});
