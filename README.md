# ConnectPlay

ConnectPlay 研究无限方格棋盘上的 `k-in-a-row` 博弈，并建设三条相互校验但不混淆的工作线：

1. 自研局势评估、胜率评估和下一手预测 AI；
2. 使用 Lean 4 形式化已知的先手必胜与后手不败结果；
3. 对尚未解决的 `G(6)` 与 `G(7)` 进行可复现的计算实验和证明探索。

浏览器是主要交互界面。终端仅用于开发、自动测试和服务器训练任务。

## 当前状态

项目已完成第一个非 Lean 正确性基线：稀疏无限棋盘规则内核、独立参考实现、
小状态空间穷举、自动渐进 MCTS 分析和浏览器棋盘。Lean 形式化已完成 `G(2)`、`G(3)` 的
显式先手必胜证明，以及由有限搜索证书提升得到的严格 `G(4)` 先手必胜证明；神经网络
训练与其余数学证明尚未开始。

- [正式规则](docs/RULES.md)
- [实施计划](docs/PLAN.md)
- [系统架构](docs/ARCHITECTURE.md)
- [本地搜索基线](docs/SEARCH.md)
- [Lean 形式化](docs/LEAN.md)
- [搜索证书与 Lean 检查](docs/CERTIFICATES.md)

## 本地运行

需要 Python 3.12+、uv、Node.js 24+ 和 npm。

```bash
uv sync --extra dev --extra web --default-index https://pypi.org/simple
cd frontend
npm ci
npm run build
cd ..
.venv/bin/uvicorn connectplay.web:app --host 127.0.0.1 --port 8000
```

浏览器访问 `http://127.0.0.1:8000`。

## 验证

```bash
.venv/bin/ruff check src tests scripts
.venv/bin/pytest -q
cd frontend && npm run build
```

任何界面展示都必须区分以下三类结果：

- `模型估计`：神经网络或搜索产生的概率与分数；
- `计算证书`：可由独立检查器重放的有限证据；
- `Lean 已验证`：由 Lean 内核检查通过的定理。
