# Auto ATR Pipeline (5y 2D/3D/4D) — Ryan

零运维方案：**Fork 本仓库 → 加一个 API Key → 自动定时跑**。脚本会：
1) 尝试使用 **Nasdaq Data Link (CHRIS)** 连续合约拉取日线（5年）。
2) 回退到 **Yahoo Finance**（仅少数标的）。
3) 将日线聚合为 **2D/3D/4D** 非重叠K线。
4) 计算 **ATR(14, Wilder)** 并输出 **ATR2D/ATR3D/ATR4D 的均值**到 `data/atr_summary.csv`。

## 一次性配置（约 2 分钟）
1. 点击右上角 **Fork**（把仓库复制到你的 GitHub 账号）。
2. 打开 **Settings → Secrets and variables → Actions → New repository secret**：
   - Name: `NASDAQ_DATA_LINK_API_KEY`
   - Value: 你的 Data Link API Key
3. 打开 **Actions**，允许该工作流运行。

> 如需 HKEX/SGX 的数据源：把各自 5 年日线 CSV 放到 `manual_data/` 下（如 `HKTECH.csv`、`HK50.csv`、`CN50.csv`），列名需包含 `Date,Open,High,Low,Close[,Volume]`。

## 文件结构
- `src/fetch_and_compute.py`：主脚本（会读取 `mapping.json` 决定每个品种的抓取来源与顺序）。
- `mapping.json`：你的 23 个自选品类的**多源映射**与优先级。
- `.github/workflows/atr.yml`：定时任务（每天 06:00/18:00 UTC，周末额外 02/10/18 UTC）。
- `data/`：输出目录（每日覆盖/追加）。
- `manual_data/`：手动数据的 CSV 放这里（当公开源不可用时）。

## 输出示例
- `data/atr_summary.csv`：
```
symbol,ATR2D_mean,ATR3D_mean,ATR4D_mean
US500,12.34,15.67,18.90
...
```
- `data/US500_2D.csv` / `3D` / `4D`：对应聚合K线（用于抽检）。

## 注意事项
- HKEX/SGX 的免费连续合约 API 覆盖有限；脚本以 **CHRIS→Yahoo→manual** 的层级自动兜底。
- `USDJPY` 使用 **JPY 期货 (CME 6J)** 作为代理（与 USDJPY 现货互为倒数）——若需换算，我可在风控模板中统一转换。
- 你可随时调整 `mapping.json` 的 providers 顺序或新增你有权限的商业数据源。
