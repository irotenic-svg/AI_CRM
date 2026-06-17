function $(id) { return document.getElementById(id); }

/* ---------- markdown ---------- */
function renderMarkdown(raw) {
  var text = raw
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  text = text.replace(/```(\w*)\n?([\s\S]*?)```/g, function (_, lang, code) {
    return "<pre><code>" + code.replace(/^\n|\n$/g, "") + "</code></pre>";
  });

  text = text.replace(/`([^`]+)`/g, "<code>$1</code>");
  text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");

  text = text.replace(/^### (.+)/gm, "<h3>$1</h3>");
  text = text.replace(/^## (.+)/gm, "<h2>$1</h2>");
  text = text.replace(/^# (.+)/gm, "<h1>$1</h1>");

  var lines = text.split("\n");
  var out = [];
  var inUl = false;

  for (var i = 0; i < lines.length; i++) {
    var line = lines[i];
    var ulMatch = line.match(/^(\s*)[-*]\s+(.+)/);
    if (ulMatch) {
      if (!inUl) { out.push("<ul>"); inUl = true; }
      out.push("<li>" + ulMatch[2] + "</li>");
      continue;
    }
    if (inUl) { out.push("</ul>"); inUl = false; }
    if (line === "") {
      out.push("<br>");
    } else {
      out.push("<p>" + line + "</p>");
    }
  }
  if (inUl) out.push("</ul>");
  return out.join("\n").replace(/<p><\/p>/g, "");
}

/* ---------- 滚动 ---------- */
function isNearBottom() {
  var el = $("messages");
  if (!el) return true;
  return el.scrollHeight - el.scrollTop - el.clientHeight < 100;
}

function scrollToBottom(force) {
  var el = $("messages");
  if (!el) return;
  if (force || isNearBottom()) {
    el.scrollTop = el.scrollHeight;
  }
}

/* ---------- 气泡 ---------- */
function addBubble(role, html) {
  var container = $("messages");
  var row = document.createElement("div");
  row.className = "message-row " + role;

  var avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.textContent = role === "user" ? "我" : "AI";

  var bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = html;

  row.appendChild(avatar);
  row.appendChild(bubble);
  container.appendChild(row);
  scrollToBottom(true);
  return bubble;
}

/* ---------- 打字动画 ---------- */
function showTyping() {
  var container = $("messages");
  var row = document.createElement("div");
  row.className = "message-row assistant";
  row.id = "typing-row";
  var avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.textContent = "AI";
  var indicator = document.createElement("div");
  indicator.className = "typing-indicator";
  indicator.innerHTML = "<span></span><span></span><span></span>";
  row.appendChild(avatar);
  row.appendChild(indicator);
  container.appendChild(row);
  scrollToBottom(true);
}

function hideTyping() {
  var row = $("typing-row");
  if (row) row.remove();
}

function showLoading() {
  var empty = $("empty-state");
  if (empty) empty.style.display = "none";
  showTyping();
  $("chatInput").disabled = true;
  $("sendBtn").disabled = true;
}

function hideLoading() {
  hideTyping();
  $("chatInput").disabled = false;
  $("sendBtn").disabled = false;
  $("chatInput").focus();
}

/* ---------- textarea 自适应 ---------- */
function autoResize(el) {
  el.style.height = "auto";
  el.style.height = Math.min(el.scrollHeight, 200) + "px";
}

/* ---------- 聊天 ---------- */
async function streamChat(phoneNumber, query) {
  var resp = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone_number: phoneNumber, query: query }),
  });
  if (!resp.ok) {
    var text = await resp.text();
    var msg = text;
    try { var j = JSON.parse(text); msg = j.error || text; } catch (e) {}
    throw new Error(msg);
  }

  var bubble = addBubble("assistant", "");
  bubble._raw = "";

  var reader = resp.body.getReader();
  var decoder = new TextDecoder("utf-8");
  var buffer = "";

  while (true) {
    var r = await reader.read();
    if (r.done) break;
    buffer += decoder.decode(r.value, { stream: true });
    var lines = buffer.split("\n");
    buffer = lines.pop() || "";
    for (var i = 0; i < lines.length; i++) {
      var trimmed = lines[i].trim();
      if (!trimmed) continue;
      try {
        var obj = JSON.parse(trimmed);
        if (obj.delta) {
          bubble._raw += obj.delta;
          bubble.innerHTML = renderMarkdown(bubble._raw);
          scrollToBottom(false);
        }
      } catch (e) {}
    }
  }
  loadConvList();
}

async function sendMessage() {
  var phoneNumber = ($("phoneNumber").value || "").trim();
  var input = $("chatInput");
  var query = input.value.trim();

  if (!phoneNumber) {
    alert("请先在侧边栏输入手机号");
    return;
  }
  if (!query) return;

  addBubble("user", renderMarkdown(query));
  input.value = "";
  autoResize(input);
  showLoading();

  try {
    await streamChat(phoneNumber, query);
  } catch (e) {
    var errMsg = e.message || String(e);
    if (errMsg.length > 200) errMsg = errMsg.slice(0, 200) + "...";
    addBubble("assistant", "<span style='color:#ef4444'>出错了：" + errMsg + "</span>");
  } finally {
    hideLoading();
  }
}

/* ---------- 侧边栏折叠 ---------- */
var sidebarOpen = true;
function toggleSidebar() {
  sidebarOpen = !sidebarOpen;
  var sb = $("sidebar");
  var mb = $("menuBtn");
  if (sidebarOpen) {
    sb.classList.remove("collapsed");
    mb.style.display = "none";
  } else {
    sb.classList.add("collapsed");
    mb.style.display = "flex";
  }
}

/* ---------- 新对话 ---------- */
function newConversation() {
  var ts = Date.now();
  var newPhone = "conv_" + ts.toString(36);
  $("phoneNumber").value = newPhone;
  localStorage.setItem("seachat_phone", newPhone);
  updatePhoneDisplay(newPhone);
  clearMessages();
  loadConvList();
}

/* ---------- 时间分组 ---------- */
function getTimeGroup(isoStr) {
  if (!isoStr) return "earlier";
  var d = new Date(isoStr);
  var now = new Date();
  var diffDays = (now - d) / (1000 * 60 * 60 * 24);
  if (diffDays < 1) return "today";
  if (diffDays < 7) return "week";
  if (diffDays < 30) return "month";
  return "earlier";
}

var GROUP_LABELS = {
  today: "今天",
  week: "7 天内",
  month: "30 天内",
  earlier: "更早",
};

/* ---------- 对话列表 ---------- */
async function loadConvList() {
  var container = $("convItems");
  if (!container) return;
  try {
    var resp = await fetch("/chat/phones");
    var data = await resp.json();
    var phones = data.phones || [];
    var current = ($("phoneNumber").value || "").trim();

    container.innerHTML = "";
    if (phones.length === 0) {
      container.innerHTML = "<div class='conv-empty'>暂无对话</div>";
      return;
    }

    var groups = { today: [], week: [], month: [], earlier: [] };
    for (var i = 0; i < phones.length; i++) {
      var g = getTimeGroup(phones[i].last_message_at);
      if (!groups[g]) groups[g] = [];
      groups[g].push(phones[i]);
    }

    var order = ["today", "week", "month", "earlier"];
    for (var gi = 0; gi < order.length; gi++) {
      var key = order[gi];
      var items = groups[key];
      if (!items || items.length === 0) continue;

      var groupDiv = document.createElement("div");
      groupDiv.className = "time-group";

      var label = document.createElement("div");
      label.className = "time-group-label";
      label.textContent = GROUP_LABELS[key];
      groupDiv.appendChild(label);

      for (var j = 0; j < items.length; j++) {
        var p = items[j];
        var item = document.createElement("div");
        item.className = "conv-item";
        if (p.phone_number === current) item.classList.add("active");

        var title = document.createElement("span");
        title.className = "conv-title";
        title.textContent = p.phone_number;

        var meta = document.createElement("span");
        meta.className = "conv-meta";
        meta.textContent = p.message_count;

        var delBtn = document.createElement("button");
        delBtn.className = "conv-delete";
        delBtn.innerHTML = "&#10005;";
        delBtn.title = "删除此对话";
        delBtn._phone = p.phone_number;
        delBtn.addEventListener("click", function (e) {
          e.stopPropagation();
          deleteConversation(this._phone);
        });

        item.appendChild(title);
        item.appendChild(meta);
        item.appendChild(delBtn);

        item._phone = p.phone_number;
        item.addEventListener("click", function () {
          switchPhone(this._phone);
        });

        groupDiv.appendChild(item);
      }

      container.appendChild(groupDiv);
    }
  } catch (e) {
    /* 忽略 */
  }
}

/* ---------- 切换/删除 ---------- */
function updatePhoneDisplay(phone) {
  $("phoneDisplay").textContent = phone || "未设置号码";
  $("footerName").textContent = phone ? "用户 " + phone.slice(-4) : "未登录";
  $("footerPhone").textContent = phone || "";
}

async function switchPhone(phoneNumber) {
  var current = ($("phoneNumber").value || "").trim();
  if (phoneNumber === current) return;
  $("phoneNumber").value = phoneNumber;
  localStorage.setItem("seachat_phone", phoneNumber);
  updatePhoneDisplay(phoneNumber);
  loadHistory(phoneNumber);
  loadConvList();
}

function clearMessages() {
  var container = $("messages");
  container.innerHTML = "";
  var empty = document.createElement("div");
  empty.className = "empty-state";
  empty.id = "empty-state";
  empty.innerHTML = "<div class='icon'>💬</div><h3>SeaChat 对话助手</h3><p>输入你的问题，获取 AI 职业/课程咨询回答。</p>";
  container.appendChild(empty);
}

async function deleteConversation(phoneNumber) {
  if (!confirm("确认删除手机号 " + phoneNumber + " 的全部对话记录？此操作不可撤销。")) return;
  try {
    var resp = await fetch("/chat/delete/" + encodeURIComponent(phoneNumber), { method: "DELETE" });
    var data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "删除失败");
  } catch (e) {
    alert("删除失败：" + (e.message || String(e)));
    return;
  }
  var current = ($("phoneNumber").value || "").trim();
  if (phoneNumber === current) {
    $("phoneNumber").value = "";
    localStorage.removeItem("seachat_phone");
    updatePhoneDisplay("");
    clearMessages();
  }
  loadConvList();
}

async function loadHistory(phoneNumber) {
  clearMessages();
  if (!phoneNumber) return;
  try {
    var resp = await fetch("/chat/history?phone_number=" + encodeURIComponent(phoneNumber) + "&limit=100");
    var data = await resp.json();
    var msgs = data.messages || [];
    if (msgs.length === 0) return;
    var container = $("messages");
    container.innerHTML = "";
    for (var i = 0; i < msgs.length; i++) {
      var m = msgs[i];
      var role = m.role === "assistant" ? "assistant" : "user";
      addBubble(role, renderMarkdown(m.content));
    }
  } catch (e) {
    var container = $("messages");
    container.innerHTML = "<div class='empty-state'><div class='icon'>⚠️</div><h3>加载历史失败</h3><p>" + (e.message || "") + "</p></div>";
  }
}

/* ---------- 入口 ---------- */
window.addEventListener("DOMContentLoaded", function () {
  var phone = $("phoneNumber");
  var saved = localStorage.getItem("seachat_phone");
  if (saved) {
    phone.value = saved;
    updatePhoneDisplay(saved);
    loadHistory(saved);
  }
  loadConvList();

  phone.addEventListener("keydown", function (e) {
    if (e.key === "Enter") {
      e.preventDefault();
      var v = this.value.trim();
      if (v) {
        localStorage.setItem("seachat_phone", v);
        updatePhoneDisplay(v);
        loadHistory(v);
        loadConvList();
      }
    }
  });

  var input = $("chatInput");
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });
  input.addEventListener("input", function () { autoResize(this); });

  $("sendBtn").addEventListener("click", sendMessage);
  $("newChatBtn").addEventListener("click", newConversation);
  $("sidebarToggle").addEventListener("click", toggleSidebar);
  $("menuBtn").addEventListener("click", toggleSidebar);
  input.focus();
});
