# agentrun

agent 调外部命令，最烦的不是命令本身，是每家输出格式都不一样：有的往 stdout 打进度，有的把错误混进 stdout，有的挂住不动，有的一次吐 40 万字符。这个装一层信封，把「跑没跑成、为什么没跑成、输出了多少」变成固定字段，让调用方只管读 JSON。

`--` 后面原样交给子进程，不做 shell 解析。

## 做什么

一次调用固定输出**一个** JSON 对象，成功失败都输出，字段固定：

| 字段 | 含义 |
|---|---|
| `cmd` | 实际执行的 argv |
| `exit` | 子进程退出码，超时 124 |
| `class` | `ok` / `error` / `usage` / `not-found` / `not-executable` / `signal` / `timeout` |
| `timed_out` | 是否超时 |
| `duration_ms` | 墙钟耗时 |
| `stdout` `stderr` | 分离捕获，各自按字节预算截断 |
| `stdout_truncated` `stderr_truncated` | 截断标记 |
| `stdout_bytes` `stderr_bytes` | 截断前原始字节数 |
| `max_bytes` `encoding` | 本次预算与判定出的解码方式 |

几个刻意的选择：

- **stdout 与 stderr 分家**，不再让调用方猜哪一行是错误
- **截断不静默**：标记 + 原始长度都给，够判断要不要重跑
- **退出码分类**：`127` 是命令不存在，`126` 是没权限，`>=128` 是信号，超时单独 124，一眼能分出「工具坏了」和「参数错了」
- **编码自适应**：先试 UTF-8，再试本地代码页，最后 GB18030；GBK 控制台下的中文不会变成乱码
- **CRLF 归一**：Windows 输出的 `\r\n` 折成 `\n`，跨平台比对不用每处都写兼容

## 怎么跑

```bash
# 正常
python agentrun.py --json -- python -c "print('hi')"

# 5 秒超时、最多收 2KB
python agentrun.py --json --timeout 5 --max-bytes 2000 -- sh -c 'echo hi; exit 3'

# 不加 --json 打人读摘要，退出码语义不变
python agentrun.py -- git status --short
```

```bash
python -m unittest discover -s . -t .
```

退出码照抄子进程：`0` 成功、`2` 用法、`124` 超时、`127` 找不到命令。包装器自己出问题也只走 `2` 或 `127`，不吞成 `1`。

已知钝角：超时杀的是直接子进程，子进程再 fork 出去的孙进程可能活下来；要整棵树得自己上 job object 或 `taskkill /T`。

## 上游

`HKUDS/CLI-Anything`（Apache-2.0）给「把东西包成 agent 可直调的命令」这个方向；`davila7/claude-code-templates`（MIT）给「调用面要机器可读」的立场。均只借思路，见 `upstream.md`。

## 许可

MIT，见 `LICENSE`。

## 原创

上游把重点放在「让命令存在且能被调」，成功路径之外仍是一句人话或一个裸退出码。我们补的是**失败面**：固定信封、退出码分类、超时与字节预算、编码与换行归一，调用方不需要判断「这个 1 是工具崩了还是参数错了」。**上游只做到「包成 CLI」，我们往前走到「包成不需解析的信封」。**
