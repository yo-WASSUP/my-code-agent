# 代码分析服务

[English](./README.md)

基于 AI 的代码分析服务，能够根据功能需求分析代码仓库，并生成结构化的 JSON 报告，将功能映射到具体的实现位置。

## 功能特性

- **功能分析**：将问题描述映射到代码实现（文件路径、函数名、行号）
- **执行计划**：生成依赖安装和项目启动命令
- **功能验证**（可选）：在 Docker 沙箱中运行测试以验证功能

## 快速开始

### 环境要求

**核心功能（必需）：**
- Python 3.11+
- OpenAI API Key

**加分项功能（可选）：**
- Docker 用于功能验证测试
  - 不安装 Docker 也可以使用核心分析功能
  - `run_tests=true` 会在 Docker 不可用时优雅降级

### Docker 部署

```bash
# 配置环境变量
cp .env.example .env
# 编辑 .env 文件并设置你的 OPENAI_API_KEY

# 构建并启动服务
docker-compose up -d

# 查看日志
docker-compose logs -f code-analyzer
```

### 本地安装步骤

```bash
# 克隆并进入目录
cd my-code-analyzer

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# 或者: venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 文件并设置你的 OPENAI_API_KEY
```

### 运行开发服务器

```bash
# 带热重载运行
uvicorn app:app --reload --host 0.0.0.0 --port 8000

# 或使用 main.py
python main.py
```

访问 Swagger 文档：http://localhost:8000/docs



### 启用加分项功能（可选）

如果需要使用功能验证测试，请先安装 Docker：

```bash
# macOS: 安装 Docker Desktop
brew install --cask docker

# 启动 Docker Desktop（从应用程序启动）

# 验证 Docker 已安装
docker --version

# 构建测试沙箱镜像
cd sandbox
docker build -f Dockerfile.node -t code-analyzer-sandbox-node .
docker build -f Dockerfile.python -t code-analyzer-sandbox-python .
```

**注意**：如果不安装 Docker，核心分析功能仍然完全可用，只是 `run_tests=true` 会跳过功能验证部分。

## API 接口

### POST /analyze

同步分析，返回完整的 JSON 报告。

**请求示例：**
```bash
curl -X 'POST' \
  'http://0.0.0.0:8000/analyze' \
  -H 'accept: application/json' \
  -H 'Content-Type: multipart/form-data' \
  -F 'problem_description=实现`创建频道`功能 实现`在频道中发送消息`功能 实现`按时间倒序列出频道中的消息`功能' \
  -F 'code_zip=@nestjs-channel-messenger-demo-main.zip;type=application/zip' \
  -F 'run_tests=false'

# PowerShell:
curl.exe -X POST "http://localhost:8000/analyze" `
  -F "problem_description=实现`创建频道`功能" `
  -F "code_zip=@example/nestjs-channel-messenger-demo-main.zip" `
  -F "run_tests=false"
```

**响应示例：**
```json
{
  "feature_analysis": [
    {
      "feature_description": "创建频道功能",
      "implementation_location": [
        {
          "file": "src/modules/channel/channel.resolver.ts",
          "function": "createChannel",
          "lines": "13-16"
        },
        {
          "file": "src/modules/channel/channel.service.ts",
          "function": "create",
          "lines": "28-30"
        }
      ]
    },
    {
      "feature_description": "在频道中发送消息功能",
      "implementation_location": [
        {
          "file": "src/modules/message/message.service.ts",
          "function": "create",
          "lines": "29-39"
        },
        {
          "file": "src/modules/message/message.resolver.ts",
          "function": "createMessage",
          "lines": "15-17"
        }
      ]
    },
    {
      "feature_description": "按时间倒序列出频道中的消息功能",
      "implementation_location": [
        {
          "file": "src/modules/message/message.service.ts",
          "function": "findAll",
          "lines": "49-75"
        },
        {
          "file": "src/modules/message/message.resolver.ts",
          "function": "findAll",
          "lines": "20-21"
        }
      ]
    }
  ],
  "execution_plan_suggestion": "安装依赖：运行 `npm install`。以开发模式启动应用：使用 `npm run start:dev`。入口文件是 `main.ts`。",
  "functional_verification": null
}
```

### GET /health

健康检查接口。

```bash
curl http://localhost:8000/health
```

## 项目结构

```
my-code-analyzer/
├── app.py                      # FastAPI 端点
├── main.py                     # 入口文件
├── requirements.txt            # 依赖列表
├── .env.example                # 环境变量模板
├── .gitignore                  # Git 忽略规则
├── Dockerfile                  # 主服务镜像
├── docker-compose.yml          # Docker 编排
│
├── core/
│   ├── __init__.py
│   ├── agent.py               # Agent 定义 + 提示词
│   ├── schemas.py             # Pydantic 模型
│   └── tools/
│       ├── file_tools.py      # build_tree, read_file
│       ├── search_tools.py    # grep_search
│       └── test_tools.py      # detect_project, run_test
│
├── utils/
│   ├── zip_handler.py         # 安全的 ZIP 解压
│   └── sandbox.py             # Docker 沙箱执行器
│
└── sandbox/
    ├── Dockerfile.node        # Node.js 测试环境
    └── Dockerfile.python      # Python 测试环境
```

## 配置说明

| 环境变量 | 说明 | 默认值 |
|---------|------|--------|
| `OPENAI_API_KEY` | OpenAI API 密钥（必需） | - |
| `HOST` | 服务器主机地址 | 0.0.0.0 |
| `PORT` | 服务器端口 | 8000 |

## 支持的项目类型

- **Node.js**：检测 `package.json`，支持 npm/yarn/pnpm
- **Python**：检测 `requirements.txt`/`pyproject.toml`，支持 pip/poetry

## 安全性

- ZIP 解压包含路径遍历保护
- 测试在隔离的 Docker 容器中运行，设有资源限制
- 所有容器使用非 root 用户

## 许可证

MIT
