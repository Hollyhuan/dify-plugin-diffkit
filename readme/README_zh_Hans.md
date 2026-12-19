# DiffKit for Dify

在 Dify 工作流、Chatflow 和 Agent 中直接对比文本与 JSON 差异。DiffKit 完全在本地运行，无需 API Key，也不会发起任何外部网络请求。

- 源代码仓库：https://github.com/Hollyhuan/dify-plugin-diffkit
- English documentation: [README.md](../README.md)

## 包含工具

| 工具 | 功能 | 典型场景 |
| --- | --- | --- |
| **文本差异对比** (`text_diff`) | 逐行对比两段文本，输出 Unified Diff、Markdown 报告、双栏 HTML 或 ndiff，并返回增删行数与变更块。 | 在人工审批前展示 AI 改稿的具体修改位置，或对比不同 Prompt 版本的输出。 |
| **JSON 差异对比** (`json_diff`) | 结构化对比两个 JSON，生成 RFC 6902 JSON Patch 与逐路径变更明细，支持忽略 `/updated_at` 等易变路径。 | 对比不同版本文档抽取出的结构化数据，或在回归评测中忽略时间戳。 |
| **应用 JSON Patch** (`json_patch`) | 以原子方式将 RFC 6902 JSON Patch（`add`、`remove`、`replace`、`move`、`copy`、`test`）应用到 JSON 文档。 | 让大模型只输出需要修改的字段操作，而不是重新生成整段大 JSON。 |
| **文本相似度评分** (`text_similarity`) | 按字符、词/中文单字或行计算 0～1 相似度与 Levenshtein 编辑距离。 | 在评测工作流中给模型回答与参考答案打分，或对文本进行近重复检测。 |

## 安装与配置

1. 在 Dify 中进入 **插件 → 从 Marketplace 安装**，搜索 **DiffKit**（或通过本地上传 `.difypkg` 安装）。
2. 点击安装即可直接使用。

### 凭证与 API 要求

无需任何 API Key、Token 或第三方账号。

### 网络连接要求

无需任何网络连接，所有计算均在 Dify 插件运行时本地完成。

## 使用示例

### 1. 忽略时间戳对比结构化输出

将两个 LLM 结构化输出节点或 HTTP 请求节点的 JSON 字符串分别传入 `original_json` 和 `modified_json`，在「忽略路径」中填入：

```text
/updated_at
/metadata/request_id
```

随后可在 **条件分支（IF/ELSE）** 节点中判断 `change_count > 0`，只在关键字段发生变化时触发后续流程。

### 2. 使用 Apply JSON Patch 修改 JSON

将目标 JSON 传入 `target_json`，将 RFC 6902 Patch 数组传入 `patch`：

```json
[
  {"op": "replace", "path": "/status", "value": "approved"},
  {"op": "add", "path": "/tags/-", "value": "reviewed"}
]
```

如果任意一步操作失败（例如 `test` 断言不匹配），工具不会返回部分修改的结果，并会指出失败的操作序号。

## 隐私说明

DiffKit 不收集、不存储、不记录用户输入内容，也不向任何第三方发送数据。详见 [PRIVACY.md](../PRIVACY.md)。

## 开源协议

MIT
