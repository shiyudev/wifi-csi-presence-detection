# WiFi CSI 存在检测（Wi-Fi CSI Presence Detection）

基于 **ESP32-C6 + ESPectre** 固件的 Wi-Fi CSI 人体移动检测项目。
利用 Wi-Fi 信道状态信息（Channel State Information, CSI）实现房间内
「有移动 / 无移动」（motion / idle）的实时判别。

> 本科生软件工程项目 · 第二阶段：正式多场景采集 + 真数据模型训练（Model_v9）

**📋 项目进度（时间线 / 已完成 / 未完成 / 下一步）：见 [PROGRESS.md](PROGRESS.md)**

## 团队成员

| 成员 | GitHub | 主要分工 |
|---|---|---|
| 倪世豫 | [@shiyudev](https://github.com/shiyudev) | 工具链开发（espectre_csi/ 核心库、scripts/ 命令行工具、模拟器与端到端测试）<br>Web 控制台（webapp.py + dashboard.html，与何储安、刘羽萱共同开发）<br>真机链路打通与检测试运行、工具链真机适配 5 处修复（Origin 头 / 断流自动重连 / wait_ready 兼容 / 特征除零保护 / 检测线程生命周期）<br>协议资料整理（与何储安、刘羽萱共同）、PRD 与项目提案（与颜子程合写）、正式实验计划设计、首次周会工作分解<br>实验场地记录（Room_6B514/）、应用演示站（[应用演示/](应用演示/)）、三类动作 / 四类采集（11-17 / 11-30 / 12-02，与颜子程）、GitHub 仓库建立与文档维护 |
| 颜子程 | [@elmetaph](https://github.com/elmetaph) | 全部模型训练：Model_v2、detector_v1、V8/V9 训练管线（数据防泄漏划分、画线标注与逐窗核对流程）、官方录制工具（[CSI_Official_Recorder/](CSI_Official_Recorder/)）整理与训练适配（load_for_training.py）<br>三类动作 / 四类采集（11-17 / 11-30 / 12-02，与倪世豫）<br>PRD 与项目提案（与倪世豫合写） |
| 王悦为 | [@wil749](https://github.com/wil749) | 浏览器端实验台 UI：二分类实验台（[csi-occupancy-ui/](csi-occupancy-ui/)）与 v10 实验台（[csi-occupancy-dashboard/](csi-occupancy-dashboard/)，动作分类 / 在场计时 / 历史记录） |
| 何储安 | [@Serena-Hca](https://github.com/Serena-Hca) | 数据分析报告（[CSI数据采集分析报告.pptx](CSI数据采集分析报告.pptx)）与项目成果展示（[CSI室内占据检测成果展示.pptx](CSI室内占据检测成果展示.pptx)），均与刘羽萱共同制作<br>Web 控制台开发（参与）、协议资料整理（参与）、数据采集（全组协作） |
| 刘羽萱 | [@Emily-liu00](https://github.com/Emily-liu00) | 数据分析报告与项目成果展示 pptx，均与何储安共同制作<br>Web 控制台开发（参与）、协议资料整理（参与）、数据采集（全组协作） |

前四轮数据采集（10-17 / 10-21 / 10-29 / 11-03）与各轮数据分析（[csi_analysis/](csi_analysis/) 脚本与图表）由全组共同完成；三类动作与四类采集（11-17 / 11-30 / 12-02）由倪世豫、颜子程完成。演示 PPT（[演示PPT/](演示PPT/)）与中期汇报 PPT（[汇报PPT/](汇报PPT/)）由全组共同完成；其中 Demo Day 定稿 PPT（小组6-WIFI CSI存在检测，16 页）与演示分工流程由倪世豫、颜子程完成。

## 硬件与网络

| 项目 | 配置 |
|---|---|
| 开发板 | ESP32-C6-DevKitC-1-N8 |
| 固件 | ESPectre Native 3.0.0（csi_profile: ht20，64 子载波） |
| 路由器 | 2.4 GHz（NovaLab-Test，信道 11，WPA2） |
| 电脑端 | Windows / Python 3.10+ |

## 环境安装

```bash
cd csi_project
pip install -r requirements.txt
```

## 快速开始

```bash
# 1. 找到设备（局域网扫描 62587 端口）
python scripts/find_device.py --subnet 192.168.31

# 2. Web 控制台（推荐：实时曲线 / 带标签采集 / 实时检测）
python scripts/webui.py          # 浏览器打开 http://127.0.0.1:8000

# 3. 命令行采集
python scripts/record.py --host <设备IP> --label walk --duration 30 \
    --description "1米往返 正常步速"

# 4. 训练模型
python scripts/train.py --data data --out models/detector.joblib

# 5. 实时检测
python scripts/run_detector.py --host <设备IP> --model models/detector.joblib
```

观察曲线可用官方 visualizer：https://espectre.dev/tools/csi-visualizer/
（与本地工具读同一路 CSI 流）。

> ⚠️ **CSI 流同时只允许一个会话**（固件限制）：
> 官方 visualizer 页面、控制台采集、实时检测三者不要同时开。

## 数据格式

每次采集在 `data/<时间戳>_<标签>/` 下生成一个会话：

- `csi.npz` —— 原始 IQ 数据（ESPectre 兼容格式：csi_data / timestamp / label 等）
- `meta.json` —— 标签、设备信息、包数、平均速率、丢帧统计

标签体系与采集纪律见各场景说明与 [Model_v2/labels.json](Model_v2/CSI_Model_v2/labels.json)。

## 目录结构

```
espectre_csi/       核心库（协议解析 / 采集 / 特征 / 训练 / 检测 / Web 后端）
  protocol.py         V8 协议解析、HTTP 流客户端、UDP 探测包
  recorder.py         带标签采集会话
  viz.py              命令行实时曲线（原始幅度 + 瀑布图）
  features.py         滑动窗口特征
  model.py            训练 / 评估 / 保存
  detector.py         实时检测与预测日志
  webapp.py           Web 控制台后端（Flask + SSE）
  dashboard.html      Web 控制台前端（Canvas 渲染）
scripts/            命令行工具（find_device / live_view / record / train /
                    run_detector / webui / sim_device / import_jsonl）
data/               采集数据（会话目录）
models/             训练好的模型（e2e_model 模拟器占位模型；
                    detector_v1 真实数据首训模型）
Model_v9/           真数据训练管线 v9（随机森林，含训练报告 / 窗口审计 / 存证）
csi-occupancy-ui/   浏览器端二分类实验台（实时检测 / 评估 / 数据 / 设置）
csi-occupancy-dashboard/  v10 实验台（动作分类 / 在场计时 / 历史记录 / CSV 导出）
采集数据_20261117/ 等  三类动作与四类采集数据（11-17 / 11-30 / 12-02 三轮）
汇报PPT/ 应用演示/   中期汇报材料（pptx / pdf）与应用场景演示页
outputs/            预测日志、实验记录（观察表 / 采集方案 / 初步结果）
docs/               ESPectre 官方协议文档与本工具链核对记录
tests/              端到端测试（模拟器全流程验证）
```

## 本仓库相对上游工具链的修复

真实设备（固件 3.0.0）验证中发现并修复：

1. **Origin 头**：固件 3.0.0 所有 HTTP 端点要求 `Origin: https://espectre.dev`，
   否则返回 403（`protocol.py` / `find_device.py`）
2. **断流自动重连**：CSI 流中断（IncompleteRead）时自动重连，
   实时可视化不再崩溃（`CSIStreamClient.packets(retry=True)`）
3. **wait_ready 兼容**：兼容 3.0.0 无 `state` 字段的 `/sensing` 响应，
   并把等待超时从 45s 缩短为 5s（外部流量模式不依赖设备端检测器就绪）
4. **特征除零保护**：真实设备存在恒定子载波，`corrcoef` 除零产生
   NaN 与警告刷屏，已改为只对非常数列求相关（`features.py`）
5. **Web 检测线程生命周期**：停止检测时 join 全部线程并释放 CSI 流，
   修复「幽灵检测线程占流导致采集 409」问题（`webapp.py`）

## 实验进度（详见 [PROGRESS.md](PROGRESS.md)）

- ✅ 真机链路验证：100 pps、0 丢帧、0 解析错误
- ✅ 端到端流水线冒烟测试（模拟器）：随机森林 / SVM 验证准确率 100%
- ✅ 第一段真实数据采集（30s empty，2991 包）
- ✅ 真机实时检测试运行（10 分钟预测日志，motion/idle 切换与人员活动吻合）
- ✅ 真实数据首训模型 `models/detector_v1`（15 段采集 672 窗口，MLP，
  测试准确率 84.3%、误报率 5%）
- ✅ 第二批采集（10-29 图书馆 3 楼）：7 场景探索（多人学习 / 区域外走动 / 进出门等）
- ✅ 浏览器端二分类实验台（实时检测 / 模型评估 / 数据与标签 / 实验设置）
- ✅ 正式采集（11-03，6B514）：4 类场景 × 5 段 = 20 份原始录制（含同步视频）
- ✅ 真数据训练管线 `Model_v9`（20 份录制全量训练，345 个 2 秒窗口，
  随机森林，标签经画线标注 + 视频对齐逐窗核对；独立测试准确率待新一轮采集）
- ✅ 三类动作采集（11-17 初采 7 段；11-30 正式 30 段）+ 浏览器端动作模型
  `csi-action-rf-v1`（29 段训练，group-CV 92.4%，非独立盲测）
- ✅ 四类采集（12-02）：鼓掌 / 打字 / 挥手 / 空屋共 29 段（含空屋基线）
- ✅ v10 实验台（动作分类 + 在场计时 + 历史记录 / CSV 导出）

详细结果见 [outputs/PRELIMINARY_RESULTS.md](outputs/PRELIMINARY_RESULTS.md)。

## 实验材料（三个采集轮次 + 模型 + 成果展示）

每个文件夹内都有各自的 README 说明，这里给最关键的结论：

| 目录 / 文件 | 内容 |
|---|---|
| `采集数据/` | 第一次真实采集：**7 类场景 × 每段 24~28 秒**（玩电脑 / 空场无人 / 走动 / 设备旁挥手 / 仅风扇 / 门口走 / 起身出教室），每段一对文件：现场照片（png）+ 检测预测日志（jsonl）。全程 100 pps、0 丢包 |
| `Model_v2/` | 首次训练的**占用检测模型**（有人/无人二分类）：82 训练窗口 + 68 测试窗口（按文件划分防泄漏），**准确率 78%**、平衡准确率 77%（基线 51%）；漏检仅 1 例，误报 14 例为后续优化方向。含 notebook、训练脚本、模型文件、完整评测报告 |
| `csi_analysis/` | 逐段数据统计（summary.json）+ 4 张分析图（运动响应对比 / 热力图 / 子载波曲线 / 频谱）+ 分析报告 pptx |
| `演示PPT/` | 项目演示 PPT（天津大学视觉版）：预录演示 + 二分类结果 + 多分类进展，含生成脚本与校徽素材；16 页 Demo Day 定稿（小组6-WIFI CSI存在检测）与演示分工流程（署名：倪世豫、颜子程） |
| `Room_6B514/` | 实验场地记录：5 张照片的位置标注（ESP32 / 路由器 / 人员位置）与项目边界说明（同一房间有人/无人，门外不计入） |
| `CSI_Official_Recorder/` | 官方采集工具 v0.3（第一次采集所用工具） |
| `CSI数据采集分析报告.pptx` | 数据采集分析报告（完整版，26MB） |
| `docs/MVP_PRD.md` | 项目 MVP PRD（G-01~G-04 需求） |
| `docs/Project_Proposal.md` | 项目提案 |
| `采集数据_20261029_图书馆/` | **第二批采集（图书馆 3 楼）**：7 场景探索（无人 / 区域外走动 / 两人学习 / 多人学习 / 单人走动 / 单人玩电脑 / 进出门），原始 CSI jsonl + 现场照片；未进入 V9 训练集 |
| `采集数据_20261103/` | **正式采集（6B514）**：4 类场景 × 5 段 = 20 份原始录制（无人 / 玩电脑 / 走动 / 门外走动），玩电脑与走动含同步视频；**Model_v9 的全量训练集**（345 个 2 秒窗口 / 690 秒） |
| `Model_v9/` | **真数据训练管线 v9**：随机森林（200 棵树 / 深度 5 / 类别平衡），画线标注 + 视频对齐的逐窗标签核对，训练报告 / 窗口审计 / 一致性验证 / SHA256 存证齐全；**尚无独立测试准确率**，待新一轮采集验证（历史 V8 留出 96.8% 不代表 V9） |
| `csi-occupancy-ui/` | 浏览器端二分类实验台：实时检测 / 模型评估 / 数据与标签 / 实验设置，内置演示数据与浏览器端推理 |
| `csi-occupancy-dashboard/` | **v10 实验台**：在 v9 二分类基础上新增动作细分（鼓掌 / 挥手 / 打字 / 未知）、在场计时、历史记录与 CSV 导出；内置动作模型 `csi-action-rf-v1`（group-CV 92.4%，非独立盲测） |
| `采集数据_20261117/` | 三类动作初步采集（7 段：打字 / 挥手 / 鼓掌），多分类可行性初探 |
| `采集数据_20261130_三类动作/` | **三类动作正式采集（30 段）**：挥手（横 / 竖）、打字、鼓掌；其中 29 段训练浏览器端动作模型 |
| `采集数据_20261202_四类动作/` | **四类采集（29 段）**：鼓掌 / 打字 / 挥手 + 空屋基线，用于后续训练与盲测验证 |
| `汇报PPT/` | 中期汇报材料：CSI项目汇报.pptx、report.pdf 与生成脚本 |
| `应用演示/` | 应用场景演示页（单文件网页，含生成脚本） |
| `CSI室内占据检测成果展示.pptx` | 项目成果展示（从数据采集、标注分析到模型训练与可视化实验台，含实验局限与下一步） |

## 协议参考

- ESPectre: https://github.com/francescopace/espectre
- 协议细节与固件源码核对记录见 `docs/`
