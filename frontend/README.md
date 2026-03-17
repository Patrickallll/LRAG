# Frontend

这是一个零构建的静态聊天前端。

## 运行方式

在项目根目录执行：

```bash
python3 -m http.server 5500
```

然后打开：

```text
http://127.0.0.1:5500/frontend/
```

## 功能

- 聊天消息展示
- 后端接口地址可配置
- 可保存本地聊天记录
- 可渲染后端返回的引用列表
- 支持 Mock 模式进行前端自测

## 后端接口

完整接口约定见：
- `docs/frontend_integration.md`

默认期望：
- 请求方法：`POST`
- 请求地址：`http://127.0.0.1:8000/api/chat`
- 请求体包含 `message` 和 `history`
- 响应体包含 `answer` 和可选的 `citations`
