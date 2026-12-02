# 指数 ERP 前端

基于 Vue 3、Vite 和 Element Plus。

```powershell
npm install
npm run dev
```

开发服务器默认运行在 `http://127.0.0.1:5173`：

- `/api/online` 代理到在线业务服务的 `http://127.0.0.1:8003/api`
- 其他 `/api` 请求代理到 Django 的 `http://127.0.0.1:8000/api`

```powershell
npm run lint
npm run test
npm run build
```
