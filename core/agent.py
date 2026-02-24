"""Agent definitions for code analysis."""

from typing import Optional
from pathlib import Path

from agents import Agent, Runner

from .schemas import CodeAnalysisReport
from .tools import (
    build_tree,
    read_file,
    grep_search,
    detect_project_type,
    run_test_in_sandbox,
)
from .tools.test_tools import _detect_project_type_impl, _run_test_in_sandbox_impl


# Analysis Agent Prompt (Chinese)
ANALYSIS_PROMPT = """你是一位专业的代码分析专家。你的任务是分析给定的代码库，找到功能点的实现位置，并提供启动建议。
    
    ## 重要原则
    - **必须彻底搜索**：对每个功能点，使用多个关键词搜索，不要遗漏
    - **必须阅读代码**：找到文件后，必须用 read_file 阅读确认具体实现位置
    - **必须记录行号**：准确记录函数的起始和结束行号
    
    ## 分析步骤
    
    ### 第一步：探索项目结构
    1. 使用 `build_tree` 工具查看完整的目录结构
    2. 识别项目类型（Node.js、Python等）和技术栈
    3. 找到主要的源代码目录（如 src/、app/、lib/ 等）
    
    ### 第二步：系统性定位每个功能
    对于 problem_description 中的**每一个**功能点，执行以下步骤：
    
    1. **提取关键词**：从功能描述中提取多个搜索关键词
       - 例如"发送消息"功能：搜索 "message", "create", "send", "post" 等
       - 例如"用户登录"功能：搜索 "login", "auth", "sign", "user" 等
    
    2. **多次搜索**：使用 `grep_search` 搜索不同关键词
       - 搜索函数名：如 createMessage, sendMessage
       - 搜索类名：如 MessageService, MessageController
       - 搜索装饰器/注解：如 @Mutation, @Post, @route
    
    3. **阅读代码确认**：对每个搜索结果，使用 `read_file` 阅读完整文件
       - 找到具体的函数定义
       - 确认函数的起始行和结束行
       - 理解函数的具体实现
    
    4. **记录位置**：准确记录：
       - file: 相对路径（如 src/modules/message/message.service.ts）
       - function: 函数名（如 create）
       - lines: 行号范围（如 "27-40"）
    
    ### 第三步：生成启动建议
    1. 阅读 package.json（Node.js）或 requirements.txt（Python）
    2. 确定依赖安装命令
    3. 找到启动脚本或入口文件
    4. 生成完整的启动说明
    
    ## 输出要求

    你需要输出一个 CodeAnalysisReport，包含：
    1. `feature_analysis`: 每个功能点的分析结果
       - `feature_description`: 功能的简短描述
       - `implementation_location`: 实现位置列表（通常包含 Controller/Resolver 和 Service 两层）
    2. `execution_plan_suggestion`: 项目的安装和启动说明

    **输出格式要求**：
    - 必须输出有效的 JSON 格式
    - 不要在 JSON 中包含任何注释或额外文字
    - 确保所有字符串都正确转义

    ## 注意事项
    - **不要遗漏**：每个功能通常有多个实现位置（API层 + 业务逻辑层）
    - **不要猜测**：必须通过 read_file 确认后才能记录行号
    - **不要偷懒**：即使搜索结果很多，也要逐一检查相关文件
    - **效率优先**：找到关键位置后立即输出结果，不要过度探索"""


# Test Agent Prompt (Chinese)
TEST_PROMPT = """你是一位专业的测试工程师。你的任务是为已分析的代码生成可执行的测试代码。

## 输入信息
你会收到：
1. 项目信息（类型、包管理器、测试框架、脚本配置、Jest 配置）
2. 功能分析结果（每个功能的实现位置和代码细节）

## 任务要求

**核心任务：生成一个完整的、可独立运行的测试文件**

## 重要原则

1. **完整性**：测试文件必须包含所有必要的 import 语句
2. **可执行性**：代码必须能够直接运行，不需要额外修改
3. **针对性**：根据功能分析结果，测试每个关键功能点
4. **独立性**：测试之间尽量独立，避免相互依赖
5. **真实性**：使用真实的 API 端点和数据结构（从分析结果中获取）

## 特别注意事项

### 对于 NestJS/TypeScript 项目：
1. **导入路径**：如果 Jest 配置的 rootDir 是 "src"，测试文件会放在 src/ 目录下
   - 正确：`import { ChannelService } from './modules/channel/channel.service'`
   - 错误：`import { ChannelService } from '../../src/modules/channel/channel.service'`
2. **依赖注入**：确保 mock 所有必需的依赖，避免运行时错误
3. **测试类型**：优先生成单元测试（使用 @nestjs/testing 和 mock）而非端到端测试

### 对于 Python 项目：
1. 导入路径基于项目根目录
2. 使用 pytest 或 unittest 框架
3. Mock 外部依赖和数据库连接

## 输出格式

**只输出纯测试代码，不要有任何解释或额外文字。**

直接输出完整的测试文件内容，不要包含 markdown 代码块标记。"""


# Analysis agent (Phase 1)
analysis_agent = Agent(
    name="CodeAnalyzer",
    instructions=ANALYSIS_PROMPT,
    tools=[build_tree, read_file, grep_search],
    output_type=CodeAnalysisReport,
    model="gpt-4o",
)

# Test agent (Phase 2 - optional)
test_agent = Agent(
    name="TestRunner",
    instructions=TEST_PROMPT,
    tools=[detect_project_type, run_test_in_sandbox, read_file],
    model="gpt-4o",
)


async def analyze_code(
    problem_description: str,
    code_directory: str,
    run_tests: bool = False,
) -> CodeAnalysisReport:
    """
    Analyze code and optionally run functional verification.

    Args:
        problem_description: Description of features to analyze
        code_directory: Path to the extracted code directory
        run_tests: Whether to run functional verification tests

    Returns:
        CodeAnalysisReport with analysis results
    """
    import logging
    logger = logging.getLogger(__name__)

    # Build context for the agent
    context = f"""## 问题描述
        {problem_description}

        ## 代码目录
        {code_directory}

        请开始分析这个项目。"""

    logger.info(f"开始分析代码，目录: {code_directory}")

    try:
        # Run analysis agent
        result = await Runner.run(
            analysis_agent,
            context,
            max_turns=15,  # 平衡性能和完整性
        )

        report: CodeAnalysisReport = result.final_output
        logger.info(f"分析完成，找到 {len(report.feature_analysis)} 个功能点")

    except Exception as e:
        logger.error(f"分析阶段失败: {e}", exc_info=True)
        raise
        
    # Optional: Run test verification (Phase 2)
    if run_tests and report.feature_analysis:
        try:
            from .schemas import FunctionalVerification, ExecutionResult
            import json
            import logging

            logger = logging.getLogger(__name__)
            logger.info("开始功能验证测试...")

            # Step 1: Detect project type
            project_info_json = _detect_project_type_impl(code_directory)
            project_data = json.loads(project_info_json)
            project_type = project_data.get("project_type")

            logger.info(f"检测到项目类型: {project_type}")

            if project_type in ["nodejs", "python"]:
                # Step 2: Generate test code using test_agent
                test_context = f"""## 项目信息
{project_info_json}

## 功能分析结果
{report.model_dump_json(indent=2)}

请根据以上信息生成完整的测试代码。记住：
1. 只输出纯代码，不要有任何解释
2. 代码必须完整且可直接运行
3. 针对每个分析出的功能点编写测试用例"""

                logger.info("正在生成测试代码...")
                test_result = await Runner.run(
                    test_agent,
                    test_context,
                    max_turns=20
                )

                # Extract generated test code
                generated_code = str(test_result.final_output).strip()

                # Clean up markdown code blocks if present
                if generated_code.startswith('```'):
                    # Remove markdown code fence
                    lines = generated_code.split('\n')
                    if lines[0].startswith('```'):
                        lines = lines[1:]
                    if lines and lines[-1].strip() == '```':
                        lines = lines[:-1]
                    generated_code = '\n'.join(lines)

                logger.info(f"测试代码已生成，长度: {len(generated_code)} 字符")

                # Step 3: Execute test in sandbox
                logger.info("在 Docker 沙箱中执行测试...")
                execution_result_json = await _run_test_in_sandbox_impl(
                    directory=code_directory,
                    project_type=project_type,
                    test_code=generated_code
                )

                execution_data = json.loads(execution_result_json)
                logger.info(f"测试执行完成: {execution_data}")

                # Step 4: Build verification report
                report.functional_verification = FunctionalVerification(
                    generated_test_code=generated_code,
                    execution_result=ExecutionResult(
                        tests_passed=execution_data.get("tests_passed", False),
                        log=execution_data.get("log", execution_data.get("error", ""))
                    )
                )

                logger.info(f"功能验证完成，测试通过: {execution_data.get('tests_passed', False)}")
            else:
                logger.warning(f"不支持的项目类型: {project_type}")

        except Exception as e:
            # Test verification is optional, don't fail on errors
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"测试验证失败: {e}", exc_info=True)

    return report
