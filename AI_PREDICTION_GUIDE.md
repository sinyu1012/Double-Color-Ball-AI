# AI 预测自动生成指南

## 二等奖覆盖审计

`python red_set_audit.py` 生成独立的二十组诊断。工作流保存为 `red-sets.json`。其中 registered_trial 只读固定百期底表，计算所有重叠的完整十期窗口。窗口并不独立，只作描述，不改变盲测的预设检验与分段规则。

exploratory_replay 仅作历史研究。用短期频率、长期频率和转移频率的正反方向共六个假设，根据过去完整六红组合的似然加权。动态规划精确计算无放回六元组分布的归一化系数并挑选前二十组。对照以相同蓝球随机抽取二十种不同红球组合。mean_red_log_gain_vs_uniform 是实际六红集合相对均匀分布的平均自然对数概率差，负值表示模型在该样本上的对数评分更低。每次从当前仓库数据重新热身，不能作为事前预测。没有任何结果回写正式预测或固定实验。

运行 `python second_prize.py --portfolio data/ai_predictions.json`。只用标准库。Second prize coverage audit 在 main 的定时 Generate AI Prediction 成功后运行，也可手动执行。只读仓库，结果 audit.json 作为工件留存 30 天。不发布、不调用模型接口。

- replay 使用当前开奖快照，热身 120 期后逐期先生成再学习。每期每套五组，滚动窗口可重叠。在线逻辑回归用快慢频率、遗漏和转移特征更新四个共享权重，组合取加性得分前五名。均匀对照共享五个蓝球。快照更新时热身期会滚动，重放不能用作开奖前登记。可传入 --history 指定同格式完整历史，并用 --start YYYY-MM-DD 限定计分起点。
- coverage_only 只比较当前 AI 组合覆盖，按 models 和 predictions 的原顺序展平，changes.index 从 1 开始。红球组合相同时保留首组，其余每组只替换一个红球并避开全部原始组合。改写结果单独留档，不加入实测成绩。
- 公平独立开奖下，每组有 15 个二等奖结果，共 C(33,6)×16 种结果。相同红球配两个不同蓝球只能覆盖 16 种。五组红球互异时覆盖 75 种达到上限，十期内至少一次的概率上限为 1−(1−75/17721088)^10。模型得分不代表真实开奖概率。

## 5.5 独立预测实验

主窗口必须短于复核窗口。程序从长窗口中扣除最近的短窗口，写入 earlier_window 和 earlier_count。首页按两段互不重叠的样本展示。旧记录保留原始累计窗口，5.0 和 5.5 的对照组均可结算。首页展示构建时使用的模板，展开后另列当前期已登记的版本。

- 入口为 `generate_ai_prediction.py` 和 `doc/prompt5.5.md`。同一期已有旧版预测时沿用原记录，下期切换。禁止用已知结果回填排行榜。
- 所有模型使用相同的真实历史与 10、30、50、100 期频次，样本不足时跳过该窗口。四种角色见 `experiment.ROLES`。比较反映模型与角色的联合表现，不能单独归因为模型能力。
- 各策略在首个可行池中保留至多 128 个合法组合，再贪心分散为 8 组，蓝球按策略轮换。模型选择候选并登记假设、观察球与两个窗口。次数由程序回填，复核窗口不一定反驳主窗口。标签是模型假设，没有信号时仅记录观察球。开奖时对原选计分，记录观察球是否出现。
- 两个对照保存在 `controls`。程序组穷举 8⁵ 个方案，排除红球完全重复，按蓝球覆盖降序、最大红球重合升序、重合平方和升序、红球覆盖降序、编号字典序选择。随机组按 ssq-v5 加期号固定种子，从全空间抽取五组，拒绝重复红球组合。对照不计入模型成功数。
- 排行榜使用六方齐全且在上海时间 21:15 前生成的共同期，按期号去重，含已开奖未归档的当前期。未开奖、旧版、部分成功及 random_simulation 排除。每组均计分，不取每期最好的一组。奖级按[常规一至六等奖](https://www.sxfc.gov.cn/upload/resources/file/2026/01/16/526598.pdf)统计，未核实特别规定生效期，不计福运奖。
- 按期计算每方五组平均红球命中数减去同期随机组均值，满 30 期后显示近似 95% 配对 t 区间，临界值按 30 和 100 期保守分档。仅供描述，未做多重比较校正。覆盖和排名不代表中奖优势。
- 离线验证用 `python3 -m unittest test_generate_ai_prediction test_prediction_rules` 和 `node test_arena.js`，不调用付费模型。

## 单期真实验证

在 main 上手动运行 Validate AI prediction，填写当前待开奖期号。此操作会消耗现有模型额度。仅在开奖前运行，结果标记为 validation_only，以 ssq-validation 工件保存 7 天，公开仓库的工件可由有读取权限的用户下载。验证不提交数据、不替换正式预测、不参与排行榜。已完成的期次先查工件，避免重复调用。

## 当前发布规则（5.5）

每个模型的 5 组选择必须全部属于本期候选。四个模型中至少两个通过时发布，全部通过标记为 `complete`，否则为 `partial`。缺失模型的标识保存在 `failures`，网站、运行摘要及历史记录都保留缺失信息。少于两个通过时任务失败，当前预测和历史文件均不更新。

生成器在每个模型通过后保存进度。Actions 在生成步骤结束后保存缓存，包括常规失败退出。手动重新运行同一期时，会检查输入指纹并复核已发布结果与缓存，仅补齐未通过的模型。号码、策略、提示词或模型配置变化可能使缓存失效。取消任务、执行器中断或缓存被淘汰时，未发布的结果可能需要重算。已通过的本期预测优先于缓存，重试未取得进展时保留原文件。

手动运行勾选 `check_only` 可只执行离线测试。实际生成可能产生费用。每次按最新开奖数据确定目标期，开奖后不得补造往期记录。以下旧版示例中的模型名、输出和 4/4 状态只作历史参考。

## 功能说明

`generate_ai_prediction.py` 脚本可以自动调用多个 AI 模型生成双色球预测数据，并保存到 `data/ai_predictions.json`。

## 前置要求

### 1. 安装依赖

```bash
pip install openai
```

### 2. 配置 API

通过环境变量设置 API 配置：

```bash
export AI_API_KEY="your-api-key"
export AI_BASE_URL="https://aihubmix.com/v1"  # 可选，有默认值
```

或创建 `.env` 文件（参考 `.env.example`）。

## 使用方法

### 运行脚本

```bash
python3 generate_ai_prediction.py
```

### 执行流程

脚本会自动完成以下步骤：

1. **加载历史数据** - 从 `data/lottery_history.json` 读取最近 30 期开奖数据
2. **获取下期信息** - 从 `next_draw` 字段获取预测目标期号和日期
3. **调用 AI 模型** - 逐个调用配置的 AI 模型生成预测
4. **验证预测数据** - 检查返回的 JSON 格式是否正确
5. **创建备份** - 备份现有的 `ai_predictions.json`
6. **保存预测** - 将新预测保存到 `data/ai_predictions.json`

### 输出示例

```
==================================================
🤖 双色球 AI 预测自动生成
==================================================

📊 加载历史开奖数据...
🎯 目标期号: 25124
📅 开奖日期: 2025年10月28日
📝 历史数据: 最近 33 期

🔮 开始生成预测...

  ⏳ 正在调用 GPT-5 模型...
  ✅ GPT-5 预测成功
  ✓ 验证通过

  ⏳ 正在调用 Claude 4.5 模型...
  ✅ Claude 4.5 预测成功
  ✓ 验证通过

  ⏳ 正在调用 Gemini 2.5 模型...
  ✅ Gemini 2.5 预测成功
  ✓ 验证通过

  ⏳ 正在调用 DeepSeek R1 模型...
  ✅ DeepSeek R1 预测成功
  ✓ 验证通过

✅ 成功生成 4/4 个模型的预测

💾 保存预测数据...
  ✓ 已创建备份: ai_predictions_backup_20251027_152701.json
  ✓ 已保存到: data/ai_predictions.json

==================================================
🎉 预测生成完成！
==================================================
```

## 生成的数据格式

```json
{
  "prediction_date": "2025-10-27",
  "target_period": "25124",
  "models": [
    {
      "prediction_date": "2025-10-27",
      "target_period": "25124",
      "model_id": "SSB-Team-001",
      "model_name": "GPT-5",
      "predictions": [
        {
          "group_id": 1,
          "strategy": "热号追随者",
          "red_balls": ["09", "16", "17", "24", "25", "31"],
          "blue_ball": "13",
          "description": "选择最近高频号码，排除上一期号码"
        }
        // ... 共 5 组预测
      ]
    }
    // ... 共 4 个模型
  ]
}
```

## 预测策略说明

每个 AI 模型会生成 5 组预测，分别采用不同策略：

1. **热号追随者** - 选择最近 30 期高频号码（排除上一期）
2. **冷号逆向者** - 选择最近 30 期低频号码（奇偶比 3:3）
3. **平衡策略师** - 多维度平衡（奇偶/大小/和值/连号）
4. **周期理论家** - 短期频率上穿长期频率的号码
5. **综合决策者** - 融合以上所有策略

## 数据验证

脚本会自动验证生成的预测数据：

- ✓ 必需字段完整性（prediction_date, target_period, model_id, model_name, predictions）
- ✓ 预测组数量正确（5 组）
- ✓ 红球数量正确（6 个）
- ✓ 红球号码已排序
- ✓ 蓝球不为空

## 注意事项

### 1. API 调用限制

- 脚本会依次调用 4 个模型，请确保 API 有足够的调用配额
- 每次调用的 timeout 设置为 180 秒（3 分钟）
- 如果某个模型调用失败，会跳过该模型继续执行

### 2. 数据备份

- 每次运行脚本都会创建备份文件
- 备份文件命名格式：`ai_predictions_backup_YYYYMMDD_HHMMSS.json`
- 备份文件与原文件在同一目录

### 3. Prompt 优化

- Prompt 模板位于脚本中的 `PROMPT_TEMPLATE` 常量
- 可根据需要修改策略说明和要求
- 参考文档：`doc/prompt.md`

### 4. 模型配置

如需添加/修改模型：

```python
MODELS = [
    {
        "id": "模型 API ID",           # API 调用时使用的模型 ID
        "name": "显示名称",            # 前端显示的模型名称
        "model_id": "数据标识"         # JSON 中的 model_id 字段
    }
]
```

## 与现有工作流集成

### 自动化流程建议

1. **自动更新历史数据**
   ```bash
   cd fetch_history
   python3 fetch_lottery_history.py
   ```

2. **生成新预测**
   ```bash
   python3 generate_ai_prediction.py
   ```

3. **提交更改**
   ```bash
   git add data/lottery_history.json data/ai_predictions.json
   git commit -m "chore: update lottery data and AI predictions"
   git push
   ```

### GitHub Actions 集成示例

```yaml
name: Update Predictions

on:
  schedule:
    - cron: '0 15 * * 0,2,4'  # 周日、周二、周四 23:00 北京时间

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.9'

      - name: Install dependencies
        run: |
          pip install requests beautifulsoup4 openai

      - name: Update lottery history
        run: |
          cd fetch_history
          python3 fetch_lottery_history.py

      - name: Generate AI predictions
        run: python3 generate_ai_prediction.py
        env:
          AI_API_KEY: ${{ secrets.AI_API_KEY }}
          AI_BASE_URL: ${{ secrets.AI_BASE_URL }}

      - name: Commit changes
        run: |
          git config user.name "GitHub Actions"
          git config user.email "actions@github.com"
          git add data/
          git commit -m "chore: auto-update predictions" || exit 0
          git push
```

## 故障排查

### 问题：JSON 解析失败

**原因**：AI 返回的内容包含额外的说明文字

**解决**：
- 脚本已自动处理 ```json 标记
- 如仍有问题，请检查 Prompt 是否强调"只返回 JSON"
- 可调整 `extract_json_from_response` 函数

### 问题：验证失败

**原因**：返回的数据格式不符合要求

**解决**：
- 查看错误提示的具体字段
- 检查红球是否排序、数量是否正确
- 确认所有必需字段是否存在

### 问题：API 调用超时

**原因**：网络延迟或模型响应慢

**解决**：
- 增加 timeout 参数（默认 180 秒）
- 检查网络连接
- 分批运行（注释掉部分模型）

## 相关文件

- `generate_ai_prediction.py` - 主脚本
- `doc/prompt.md` - Prompt 模板文档
- `data/lottery_history.json` - 历史开奖数据（输入）
- `data/ai_predictions.json` - AI 预测数据（输出）

## 许可证

本脚本仅供学习交流使用，不构成任何投资建议。
