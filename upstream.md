# upstream

两个来源，思路级，无代码搬用。

## HKUDS/CLI-Anything — Apache-2.0

- 借：把软件包成 agent 能直调的命令层，参数化、可串联。
- 没借：其 GUI 适配器与 Hub 索引；本工具只管单次执行的返回面。
- 许可 Apache-2.0，将来搬代码需保留 NOTICE；本轮无搬用。

## davila7/claude-code-templates — MIT

- 借：调用面要机器可读，配置/输出用结构化字段而不是散文。
- 没借：npx 安装与模板目录约定。
- 许可 MIT。

## 差异

CLI-Anything 解决「有没有命令」，本工具解决「命令回来的是什么形状」。上游失败时仍返回裸退出码和自由文本，这里统一成固定字段加分类码。
