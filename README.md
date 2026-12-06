# weight-doctor

> **模型权重文件诊断器**——在加载之前，把坏掉的权重文件翻译成人话。

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)

## 解决什么问题

下载模型权重时，网络拦截、404、LFS 未拉取等原因会让服务端返回的网页被当成权重文件保存下来。之后加载时，你看到的是：

```
_pickle.UnpicklingError: invalid load key, '<'
```

报错指向 pickle 反序列化，但真实原因跟 pickle 毫无关系——**文件根本就不是权重，是一个 HTML 页面**。这个坑在 ComfyUI、DeOldify、各种模型仓库里反复出现，排查全靠人工：用记事本打开文件、看大小、删了重下。

`weight-doctor` 把这件事自动化：读文件头几十个字节，识别文件真实身份，直接告诉你是什么坏、为什么坏、怎么修。

现有工具（HuggingFace 的 `.sha256`、SGLang 的 verifier）只做**校验**——告诉你"文件坏没坏"。`weight-doctor` 做的是**诊断**——告诉你"坏在哪、怎么修"。两者互补。

## 安装

```bash
pip install weight-doctor
```

或从源码：

```bash
git clone https://github.com/zhangdong8428/weight-doctor.git
cd weight-doctor
pip install -e .
```

无第三方依赖，只需要 Python 3.10+。

## 用法

诊断单个文件：

```bash
weight-doctor check model.pth
```

输出：

```
文件: model_bad.pth
大小: 39 字节
状态: 损坏
身份: HTML 错误页（403/404 拦截）
根因: 下载时服务端返回了网页（如 403 拦截、404、登录页），被当成权重保存了下来
典型报错: UnpicklingError: invalid load key '<' 或 Unsupported operand 60（60 是 '<' 的 ASCII）
建议:
  1. 换下载源重试（如 hf-mirror、ModelScope）
  2. 用 curl -I 检查 URL 返回的 Content-Type 是否是 text/html
  3. 确认是否需要登录或同意协议才能下载
  4. 下载后立刻比对官方 sha256
```

扫描整个目录：

```bash
weight-doctor check ./weights/
```

机器可读的 JSON 输出（方便接进 CI 或脚本）：

```bash
weight-doctor check ./weights/ --json
```

退出码：`0` = 全部健康，`1` = 有损坏文件，`2` = 路径错误。可以直接用在 shell 脚本里做判断。

## 能识别的情况

| 文件身份 | 典型根因 | 典型报错 |
|---|---|---|
| HTML/XML 错误页 | 403/404 拦截、登录页被当成权重保存 | `invalid load key '<'` / `operand 60` |
| Git LFS 指针未拉取 | 只用 git clone，没装 git-lfs | `UnpicklingError` |
| ZIP 压缩包 | 下载了压缩包但没解压 | 格式错误 |
| JSON 文本 / PDF / 图片 | 下载链接指向错误 | 格式错误 |
| 空文件 | 下载完全失败 | `EOFError` |
| 大片空数据 | 断点续传拼接错位 | 格式错误 / 全 0 权重 |
| 过小二进制 | 下载中途失败 | `EOFError` / 形状异常 |

## 设计原则

- **只读文件头，不读整个文件**——几 GB 的权重也是秒级诊断。
- **零第三方依赖**——装起来快，不会有依赖冲突。
- **诊断而非校验**——不替 `.sha256` 干活，专注解释"为什么坏、怎么修"。

## 边界

- 只做**基于文件头和大小的启发式判断**，不解析权重内容，也不校验 sha256。
- 识别正常二进制文件时，只能说"文件头正常"，不能保证内容完整——请另行比对官方 sha256。
- 主要面向 PyTorch / safetensors 等常见权重文件的下载事故。

欢迎提 issue 补充新的坏法规律。

## 开发

```bash
python -m unittest discover -s tests -v
```

## License

MIT
