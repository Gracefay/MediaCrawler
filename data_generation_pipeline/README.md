# 车载语音助手数据生成 Pipeline

## 项目概述

本 pipeline 专为**车机问答助手的用户 query 落域和快速回复/改写处理**设计，支持生成 7 类意图的训练数据，包含 6 种数据类型，并配备 3 种数据增强策略。

### 核心特性

1. **7 类意图分类**：CarControl, Navigation, Music, Refuse, CarQA, ChatQA, Other
2. **6 种数据类型**：单轮基线、同域连续、跨域穿插、指代/省略、标签冲突、负样本
3. **3 种增强策略**：口语化增强、语义扰动、标签噪声注入
4. **灵活配置**：支持 YAML/Excel 配置，可调配各类别分布
5. **LLM 驱动**：集成本地 Qwen 模型 API，支持高并发（48 线程）
6. **严格校验**：Pydantic 数据模型验证，确保输出格式合规

---

## 项目结构

```
data_generation_pipeline/
├── config/
│   ├── intents_def.yaml          # 7 类意图定义、槽位、话术模板
│   └── pipeline_config.yaml      # 分布权重、生成比例、增强参数
├── core/
│   ├── schema.py                 # Pydantic 数据模型（严格校验格式）
│   ├── intent_registry.py        # 意图加载、槽位解析、模板引擎，支持 Excel
│   ├── seed_pool.py              # 种子池管理（加权采样、分布控制）
│   └── llm_client.py             # Qwen LLM API 客户端（48 并发）
├── generators/
│   ├── single_turn.py            # 单轮基线生成器
│   └── multi_turn/
│       ├── same_domain.py        # 同域连续型 (Type B)
│       ├── cross_domain.py       # 跨域穿插型 (Type C)
│       ├── omission_pronoun.py   # 指代/省略 + 模式突变型 (Type D)
│       ├── bilingual.py          # 中英文切换型 (Type E)
│       ├── conflict.py           # 标签 - 语义冲突型
│       └── negative.py           # 拒识/负样本型
├── augmentation/
│   ├── colloquial.py             # 口语化增强（语气词、同义词替换）
│   ├── semantic_perturb.py       # 语义扰动（槽位打乱、句式改写）
│   └── label_noise.py            # 小批量标签噪声注入（5%）
├── pipeline/
│   ├── orchestrator.py           # 主控制器（串联流程、并发调度）
│   ├── formatter.py              # 严格格式化（<label>包裹、CarQA 特殊处理）
│   └── validator.py              # 输出合规校验、分布统计
├── scripts/
│   └── run_pipeline.py           # 启动入口
└── outputs/
    ├── train_seed.jsonl          # 种子数据
    ├── train_final.jsonl         # 最终数据
    ├── stats_report.json         # 统计报告
    └── asr.txt                   # ASR 格式（key\ttext）
```

---

## 安装依赖

```bash
pip install pydantic pyyaml pandas openpyxl requests
```

---

## 配置文件详解

### 1. `config/intents_def.yaml` - 意图定义

**用途**：定义 7 类意图的描述、槽位、话术模板

**格式示例**：
```yaml
intents:
  - name: CarControl
    description: 面向语音助手的，车机端硬件模块控制需求
    slots:
      module: [空调，座椅通风，座椅加热，车窗，天窗]
      position: [前排，后排，驾驶位，副驾，全部]
      action: [打开，关闭，调大，调小，调到]
      level: [一档，二档，三档，最大，最小]
    templates:
      - "{position}{module}{action}"
      - "{position}{module}{action}{level}"
      - "把{position}{module}{action}{level}"
    examples:
      - "打开空调"
      - "座椅通风调到二档"
```

**必填字段**：
- `name`: 意图名称（必须是 7 类之一）
- `description`: 意图描述
- `slots`: 槽位定义（字典，键为槽位名，值为可能值列表）
- `templates`: 话术模板（支持 `{槽位}` 或`{值 1| 值 2| 值 3}` 内联选择）

### 2. `config/pipeline_config.yaml` - Pipeline 配置

**用途**：控制生成比例、LLM 参数、增强策略等

**关键配置项**：
```yaml
# LLM API 配置
llm:
  api_url: "http://localhost:8000/v1/chat/completions"
  auth_token: ""           # 可选认证 token
  host_header: ""          # 可选 Host 头
  model_name: "qwen2.5-72b"

# 生成参数
generation:
  seed_count_per_intent: 50   # 每类意图的种子数量
  augmentation_ratio: 1.5     # 增强倍数（1.5 = 增加 50%）
  noise_ratio: 0.05           # 标签噪声比例（5%）

# 数据类别分布权重
distribution:
  single_turn_weight: 0.25      # 单轮基线
  same_domain_weight: 0.20      # 同域连续
  cross_domain_weight: 0.20     # 跨域穿插
  pattern_shift_weight: 0.15    # 模式突变
  bilingual_weight: 0.10        # 中英切换
  negative_weight: 0.10         # 负样本

# 并发设置
concurrency:
  max_workers: 48  # 最大并发 API 调用数
```

### 3. Excel 配置格式（可选）

**用途**：通过 Excel 表格管理话术，适合非技术人员维护

**表头要求**：
| 模块 | 话术 | 意图 | 其他列... |
|------|------|------|----------|
| 座椅通风 | {前排 | 第一排 | 后排} 座椅通风调到{X 挡} | CarControl | ... |
| 导航 | 导航到{目的地} | Navigation | ... |

**使用说明**：
- `模块` 列：功能模块名称（如"座椅通风"）
- `话术` 列：支持`{选项 1| 选项 2| 选项 3}` 内联槽位
- `意图` 列：必须是 7 类意图之一
- 其他列：会被忽略

**运行命令**：
```bash
python scripts/run_pipeline.py --excel config/intents.xlsx
```

---

## 数据类型定义

### A. 单轮基线型 (Single-turn Baseline)
- **来源**：从 Excel/YAML 读取模板，填槽生成种子数据
- **增强**：口语化、语义扰动扩充 1.5 倍
- **特点**：确保标签正确，覆盖所有槽位组合
- **示例**：
  ```json
  {"qaId": "abc123", "history": [["打开空调", "<label>CarControl</label>"]], "carType": null}
  ```

### B. 同域连续型 (Same-domain Continuous)
- **场景**：最近几轮都是同一 label，后续用代词指代
- **目的**：教会模型结合历史打出正确 label
- **示例**：
  ```
  T-2: Q: 搜青花瓷 | A: <label>Music</label>
  T-1: Q: 第 6 首 | A: <label>Music</label>
  T:   Q: 暂停 | A: <label>Music</label>
  ```

### C. 跨域穿插型 (Cross-domain Interleaved)
- **场景**：标签序列有中断，甚至跨好几轮后返回
- **目的**：训练模型处理话题跳跃
- **示例**：
  ```
  T-3: 导航到机场 | <label>Navigation</label>
  T-2: 放首歌 | <label>Music</label>
  T-1: 避开拥堵 | <label>Navigation</label>
  ```

### D. 模式突变型 (Pattern Shift)
- **场景**：连续 4-5 轮相同 label 后突然转变
- **目的**：防止模型被规律框住
- **示例**：
  ```
  T-4: 打开空调 | <label>CarControl</label>
  T-3: 调低温度 | <label>CarControl</label>
  T-2: 风量调小 | <label>CarControl</label>
  T-1: 导航回家 | <label>Navigation</label>  <- 突变!
  ```

### E. 中英文切换型 (Bilingual Switch)
- **场景**：中英文轮次快速切换
- **目的**：锻炼模型语种切换能力
- **示例**：
  ```
  T-2: 播放音乐 | <label>Music</label>
  T-1: Play the next song | <label>Music</label>
  T:   音量调大 | <label>CarControl</label>
  ```

### F. 标签 - 语义冲突型 (Label-Semantic Conflict)
- **场景**：query 表面语义像 A 意图，实际标注为 B 意图
- **目的**：处理歧义和边界 case
- **示例**：
  ```
  Query: "我想听导航语音" (表面像 Music) -> Label: <label>Navigation</label>
  ```

### G. 拒识/负样本型 (Refuse/Negative)
- **场景**：ASR 错误、语义缺失、误触发
- **目的**：提高模型拒识能力
- **示例**：`"..."`, `"呃呃呃"`, `"测试测试"`, `""`

---

## 运行指南

### 基本运行
```bash
cd data_generation_pipeline
python scripts/run_pipeline.py
```

### 自定义配置
```bash
# 使用自定义配置文件
python scripts/run_pipeline.py \
  --config config/my_config.yaml \
  --intents config/my_intents.yaml \
  --output my_outputs

# 从 Excel 加载意图
python scripts/run_pipeline.py --excel config/intents.xlsx

# 仅验证已有数据
python scripts/run_pipeline.py --validate outputs/train_final.jsonl

# 设置随机种子（复现结果）
python scripts/run_pipeline.py --seed 42
```

### 命令行参数
| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--config` | Pipeline 配置文件路径 | `config/pipeline_config.yaml` |
| `--intents` | 意图定义 YAML 路径 | `config/intents_def.yaml` |
| `--excel` | Excel 文件路径（替代 YAML） | `None` |
| `--output` | 输出目录 | `outputs` |
| `--validate` | 验证 JSONL 文件（不生成） | `None` |
| `--seed` | 随机种子 | `42` |

---

## 输出文件格式

### 1. `train_seed.jsonl` - 种子数据
每行一个 JSON 对象：
```json
{
  "qaId": "a1b2c3d4e5f6g7h8",
  "history": [["打开空调", "<label>CarControl</label>"]],
  "carType": null
}
```

### 2. `train_final.jsonl` - 最终数据
包含所有类型的数据，格式同上，但 history 可能有多轮：
```json
{
  "qaId": "xyz789",
  "history": [
    ["播放周杰伦的歌", "<label>Music</label>"],
    ["下一首", "<label>Music</label>"],
    ["暂停", "<label>Music</label>"]
  ],
  "carType": null
}
```

### 3. `asr.txt` - 音频合成用
格式：`key\ttext`（第一列 key，第二列 query 文本）
```
a1b2c3d4e5f6g7h8	打开空调
xyz789_0	播放周杰伦的歌
xyz789_1	下一首
xyz789_2	暂停
```
**注意**：多轮对话的 key 带 `_i` 后缀（i 从 0 开始）

### 4. `stats_report.json` - 统计报告
```json
{
  "total_samples": 3723,
  "single_turn": 1200,
  "multi_turn": 2523,
  "total_turns": 12456,
  "by_category": {
    "single_turn": 1200,
    "same_domain": 902,
    "cross_domain": 858,
    "pattern_shift": 541,
    "mixed": 222
  },
  "by_intent": {
    "CarControl": 850,
    "Navigation": 620,
    "Music": 580,
    "CarQA": 510,
    "ChatQA": 490,
    "Other": 380,
    "Refuse": 293
  },
  "avg_turns_per_conversation": 3.35,
  "generated_at": "2024-01-15T10:30:00"
}
```

---

## 分类与处理规则

### 7 类意图定义

| 标签 | 定义 | 处理规则 |
|------|------|----------|
| `<label>CarControl</label>` | 车机端硬件模块控制需求 | 仅输出标签 |
| `<label>Navigation</label>` | 导航需求 | 仅输出标签 |
| `<label>Music</label>` | 音乐播放需求 | 仅输出标签 |
| `<label>Refuse</label>` | 非人交互或语义严重缺失 | 仅输出标签 |
| `<label>CarQA</label>` | 与车/比亚迪相关的问答 | 标签 + 改写问句 + `<carType>` |
| `<label>ChatQA</label>` | 与车无关的知识/陪伴/娱乐 | 标签 + 直接回答 |
| `<label>Other</label>` | 需联网/调用工具的需求 | 标签 + 直接回答 |

### CarQA 特殊处理
- **车型提取**：自动识别比亚迪车型（汉、唐、宋、元、秦、海豹等），用`<carType></carType>` 包裹
- **上下文继承**：对指代词（"这车"、"它"）进行消解，改写为完整问句

**示例**：
```
输入："这车续航多少"
输出：
<label>CarQA</label>
比亚迪汉的续航是多少？
<carType>汉</carType>
```

---

## 数据增强策略

### 1. 口语化增强 (Colloquial)
- **技术**：添加语气词、填充词、同义词替换、句式变换
- **强度**：0.0-1.0（默认 0.7）
- **示例**：
  - 原句：`"打开空调"`
  - 增强：`"那个，帮我打开一下空调呗"`

### 2. 语义扰动 (Semantic Perturbation)
- **技术**：槽位值替换、语序调整、修饰语增删
- **强度**：0.0-1.0（默认 0.5）
- **示例**：
  - 原句：`"导航到北京机场"`
  - 扰动：`"去首都机场，避开拥堵"`

### 3. 标签噪声注入 (Label Noise)
- **比例**：5%（可配置）
- **类型**：随机翻转、混淆意图交换
- **目的**：提高模型鲁棒性

---

## LLM 集成配置

本 pipeline 使用**本地部署的 Qwen2.5-72B**模型生成数据。

### API 配置
在 `pipeline_config.yaml` 中设置：
```yaml
llm:
  api_url: "http://localhost:8000/v1/chat/completions"
  auth_token: "your-token-if-needed"
  host_header: "your-host-header"
  model_name: "qwen2.5-72b"
```

### 并发控制
- **默认**：48 个并发工作线程
- **调整**：修改 `concurrency.max_workers` 配置项

---

## FAQ

### Q1: 如何调整各类数据的比例？
修改 `pipeline_config.yaml` 中的 `distribution` 部分：
```yaml
distribution:
  single_turn_weight: 0.30   # 提高单轮比例
  same_domain_weight: 0.15   # 降低同域比例
  # ...
```

### Q2: 如何添加新的意图类别？
1. 在 `intents_def.yaml` 中添加新意图定义
2. 在 `core/schema.py` 的 `IntentLabel` 枚举中添加新值
3. 重新运行 pipeline

### Q3: Excel 模板在哪里下载？
参考 `config/intents_def.yaml` 的结构创建 Excel，表头必须包含：`模块 `、` 话术`、` 意图`

### Q4: 生成的数据质量不高怎么办？
- 检查 LLM 是否正确部署并可访问
- 增加 `seed_count_per_intent` 生成更多种子
- 调整 `augmentation.intensity` 降低增强强度
- 手动审核 `train_seed.jsonl` 确保种子质量

### Q5: 如何只生成特定类型的数据？
修改 `pipeline_config.yaml`，将不需要的类型权重设为 0：
```yaml
distribution:
  bilingual_weight: 0.0   # 不生成中英切换数据
  # ...
```

### Q6: ASR 文件的 key 如何生成？
- 单轮：MD5(query + label) 前 16 位
- 多轮：单轮 key + `_i` 后缀（i 为轮次索引，从 0 开始）

---

## 扩展开发

### 添加新的生成器
1. 在 `generators/multi_turn/` 创建新模块
2. 实现 `generate_batch(count)` 方法
3. 在 `orchestrator.py` 中注册

### 添加新的增强策略
1. 在 `augmentation/` 创建新模块
2. 实现 `augment_batch(data_list, ratio)` 方法
3. 在 `orchestrator.py` 的 `_augment_seeds()` 中调用

---

## 许可证

MIT License

---

## 联系方式

如有问题请提交 Issue 或联系开发团队。
