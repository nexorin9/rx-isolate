# HIS 嵌入集成指南

## 隔离舱嵌入模式说明

隔离舱支持两种集成模式：
1. **独立 URL 模式**：直接通过浏览器访问隔离舱页面
2. **iframe 嵌入模式**：将隔离舱嵌入到 HIS 系统中

---

## 独立 URL 模式

直接通过 URL 参数传入处方数据：

```
http://localhost:8000/src/frontend/isolate.html?prescription_id=RX123456&session_id=SES789&doctor_id=D10001&department=内科&drug_name=头孢克洛&dosage=250mg&route=口服&frequency=每日3次&severity=medium
```

### URL 参数说明

| 参数 | 说明 | 示例 |
|------|------|------|
| prescription_id | 处方ID（唯一标识） | RX123456 |
| session_id | 会话ID（用于关联操作） | SES789 |
| doctor_id | 医师工号 | D10001 |
| department | 科室名称 | 内科 |
| drug_name | 药品名称 | 头孢克洛 |
| dosage | 剂量 | 250mg |
| route | 给药途径 | 口服 |
| frequency | 频率 | 每日3次 |
| severity | 严重度（high/medium/low） | medium |
| timestamp | 操作时间（ISO 格式） | 2026-05-31T10:30:00 |

---

## iframe 嵌入模式

### 父页面配置

在 HIS 页面中嵌入隔离舱：

```html
<iframe
  id="isolationCabinFrame"
  src="http://localhost:8000/src/frontend/isolate.html"
  width="100%"
  style="border: none; min-height: 500px;"
></iframe>
```

### 初始化处方数据

使用 postMessage 向隔离舱发送处方数据：

```javascript
const frame = document.getElementById('isolationCabinFrame');

frame.onload = function() {
  // 等待 iframe 加载完成后发送初始化数据
  frame.contentWindow.postMessage({
    type: 'init_prescription',
    prescription_id: 'RX123456',
    session_id: 'SES789',
    doctor_id: 'D10001',
    department: '内科',
    timestamp: new Date().toISOString(),
    ai_suggestion: {
      drug_name: '头孢克洛',
      dosage: '250mg',
      route: '口服',
      frequency: '每日3次',
      severity: 'medium'
    }
  }, '*');
};
```

### 接收操作结果

监听来自隔离舱的操作结果：

```javascript
window.addEventListener('message', function(event) {
  // 验证消息来源（生产环境建议校验 origin）
  if (event.data && event.data.type === 'isolation_cabin_result') {
    console.log('医师操作结果:', event.data);

    // event.data 包含:
    // - prescription_id: 处方ID
    // - session_id: 会话ID
    // - action: 操作类型 ('confirm' 或 'modify')
  }
});
```

### 跨域通信错误处理

```javascript
window.addEventListener('message', function(event) {
  // 错误处理：检查消息格式
  if (!event.data || typeof event.data !== 'object') {
    console.warn('Received invalid message format');
    return;
  }

  if (event.data.type === 'isolation_cabin_result') {
    // 处理正常结果
    handleCabinResult(event.data);
  }
});

// 错误处理：监听错误事件
window.addEventListener('messageerror', function(event) {
  console.error('Message error:', event);
  // 降级处理：提示医师手动确认
  alert('处方确认通信异常，请手动确认处方信息');
});
```

### 自适应高度调整

隔离舱会根据内容自动调整高度，并通过 postMessage 通知父页面：

```javascript
// 监听隔离舱的高度调整请求
window.addEventListener('message', function(event) {
  if (event.data && event.data.type === 'cabin_height_change') {
    const frame = document.getElementById('isolationCabinFrame');
    if (frame && event.data.height) {
      frame.style.minHeight = event.data.height + 'px';
    }
  }
});
```

---

## 集成检查清单

- [ ] 隔离舱服务已启动（默认 http://localhost:8000）
- [ ] iframe 已正确配置 src 属性
- [ ] 父页面已实现 postMessage 初始化逻辑
- [ ] 父页面已实现结果接收监听器
- [ ] 跨域错误处理已实现
- [ ] 医师操作后能正确关闭或隐藏隔离舱

---

## 注意事项

1. **CORS 配置**：后端已配置 CORS 允许跨域访问
2. **API 地址**：前端默认 API 地址为 `http://localhost:8000`，可通过修改 `isolate.html` 中的 `API_BASE` 变量调整
3. **session_id**：建议使用唯一会话ID，便于关联审计日志
4. **severity**：严重度影响隔离舱颜色显示（high=红色、medium=黄色、low=绿色）