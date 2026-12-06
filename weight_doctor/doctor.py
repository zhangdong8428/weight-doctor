"""核心诊断逻辑：看文件头、判身份、给结论。

设计原则：只看文件开头少量字节，不读整个大文件，所以几 GB 的权重也是秒级诊断。
"""

from pathlib import Path  # 路径对象

from .models import Diagnosis, Health  # 导入数据模型


def read_head(path: Path, n: int = 64) -> bytes:  # 读文件前 n 个字节；返回 bytes（字节串）
    with path.open("rb") as f:  # 二进制只读打开，with 自动关闭文件
        return f.read(n)  # 只读前 64 字节——判断身份不需要读全部内容


def sniff(head: bytes) -> str:  # 核心：根据文件头字节判断真实身份，返回身份文字
    trimmed = head.lstrip()  # 去掉开头的空白字节，避免空格干扰判断

    if trimmed.startswith(b"<"):  # HTML/XML 都以 "<" 开头
        lower = head[:512].lower()  # 取前 512 字节转小写，用来找关键词
        if b"git-lfs" in lower:  # 有些 LFS 错误页会提到 git-lfs
            return "HTML 错误页"
        if any(k in lower for k in (b"403", b"404", b"forbidden", b"not found", b"denied")):
            return "HTML 错误页（403/404 拦截）"  # 明确是访问被拒
        return "HTML/XML 文本"  # 其他 HTML 页面

    if trimmed.startswith(b"version https://git-lfs"):  # Git LFS 指针文件的固定开头
        return "Git LFS 指针（大文件未拉取）"

    if trimmed.startswith(b"PK"):  # ZIP 压缩包的魔数
        return "ZIP 压缩包"

    if trimmed.startswith(b"{") or trimmed.startswith(b"["):  # JSON 以大括号或中括号开头
        return "JSON 文本"

    if trimmed.startswith(b"%PDF"):  # PDF 文件的魔数
        return "PDF 文档"

    if trimmed.startswith(b"\x89PNG"):  # PNG 图片的魔数
        return "PNG 图片"

    if trimmed.startswith(b"\xff\xd8\xff"):  # JPEG 图片的魔数
        return "JPEG 图片"

    if trimmed.startswith(b"\x00" * 4):  # 开头连续多个 0 字节，多半是空填充或稀疏文件
        return "可疑空数据"

    return "二进制文件"  # 不符合任何已知错误特征，当作正常二进制


def diagnose(path: Path) -> Diagnosis:  # 对单个文件做完整诊断，返回结构化结论
    size = path.stat().st_size  # 先拿文件大小
    name = path.name  # 文件名

    if size == 0:  # 空文件：下载完全失败或创建了占位文件
        return Diagnosis(
            name, size, Health.BROKEN, "空文件",
            "下载没有真正开始，或创建了 0 字节的占位文件",
            "torch.load 报 EOFError / 文件无法读取",
            ["删除后重新下载", "检查下载命令的返回码是否为 0", "确认磁盘空间充足"],
        )

    head = read_head(path)  # 读文件头
    identity = sniff(head)  # 判断身份

    # 下面按身份分支，给出针对性的根因、报错、修复建议
    if "HTML" in identity or "XML" in identity:  # HTML/XML 错误页——最常见
        return Diagnosis(
            name, size, Health.BROKEN, identity,
            "下载时服务端返回了网页（如 403 拦截、404、登录页），被当成权重保存了下来",
            "UnpicklingError: invalid load key '<' 或 Unsupported operand 60（60 是 '<' 的 ASCII）",
            [
                "换下载源重试（如 hf-mirror、ModelScope）",
                "用 curl -I 检查 URL 返回的 Content-Type 是否是 text/html",
                "确认是否需要登录或同意协议才能下载",
                "下载后立刻比对官方 sha256",
            ],
        )

    if "LFS 指针" in identity:  # Git LFS 大文件没拉取
        return Diagnosis(
            name, size, Health.BROKEN, identity,
            "仓库里存的是 LFS 指针文本，真正的权重需要用 git lfs 拉取",
            "torch.load 报 UnpicklingError，文件内容其实是一段文本",
            ["安装 git-lfs 并执行 git lfs pull", "或用 huggingface_hub / modelscope 的下载 API 代替 git clone", "确认仓库开启了 LFS 且有权限"],
        )

    if identity == "ZIP 压缩包":  # 压缩包没解压
        return Diagnosis(
            name, size, Health.BROKEN, identity,
            "拿到的是压缩包，还没解压出真正的权重文件",
            "torch.load 无法解析 zip 格式",
            ["先解压：unzip 文件名.zip", "确认解压出来的 .pth/.safetensors 路径正确"],
        )

    if identity in ("JSON 文本", "PDF 文档", "PNG 图片", "JPEG 图片"):  # 下载到了完全不相干的文件
        return Diagnosis(
            name, size, Health.BROKEN, identity,
            "下载到的是文档/图片，不是模型权重——通常是 URL 指向错了",
            "torch.load 报格式错误",
            ["核对下载 URL 是否指向真实的权重文件", "重新从官方模型页获取正确的下载链接"],
        )

    if identity == "可疑空数据":  # 开头全 0
        return Diagnosis(
            name, size, Health.BROKEN, identity,
            "文件开头是大片空字节，可能是断点续传拼接错位或磁盘写入异常",
            "torch.load 报格式错误或加载出全 0 的无效权重",
            ["删除文件后完整重下，不要用 curl -C - 断点续传拼接", "换一块磁盘或挂载路径重试"],
        )

    if size < 1024:  # 二进制但特别小——"二进制"里也要防一手截断
        return Diagnosis(
            name, size, Health.BROKEN, "疑似截断的二进制文件",
            f"文件只有 {size} 字节，远小于常见权重的体积，下载可能在中途失败了",
            "torch.load 报 EOFError 或 tensor 形状异常",
            ["删除后重新完整下载", "用 sha256 比对官方公布的指纹", "检查网络是否稳定"],
        )

    return Diagnosis(  # 都没问题：二进制、大小正常
        name, size, Health.HEALTHY, identity,
        "文件头正常，大小合理（本工具不校验内容指纹，需另行比对 sha256）",
        "",
        ["如需更强的保证，请比对官方 sha256"],
    )
