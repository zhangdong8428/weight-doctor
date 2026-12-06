"""命令行入口：weight-doctor check <文件或目录>。"""

import argparse  # 标准库：解析命令行参数
import json  # 标准库：JSON 输出用
import sys  # 标准库：退出码用
from pathlib import Path  # 路径对象

from . import __version__  # 导入版本号
from .doctor import diagnose  # 导入诊断函数
from .models import Diagnosis  # 导入诊断结果类型


def render_text(d: Diagnosis) -> str:  # 把诊断结果排版成人能读的文字
    status = "健康" if d.ok else "损坏"  # 三元表达式：健康显示"健康"，否则"损坏"
    lines = [  # 用列表逐行拼装输出，最后 join 成一段文字
        f"文件: {d.filename}",
        f"大小: {d.size} 字节",
        f"状态: {status}",
        f"身份: {d.identity}",
    ]
    if not d.ok:  # 只有损坏的文件才显示根因、报错、建议
        lines += [
            f"根因: {d.cause}",
            f"典型报错: {d.symptom}",
            "建议:",
        ]
        lines += [f"  {i}. {fix}" for i, fix in enumerate(d.fixes, 1)]  # enumerate 从 1 开始编号
    else:
        lines.append(f"说明: {d.cause}")
    return "\n".join(lines)  # 用换行符把各行连起来


def render_json(results: list[Diagnosis]) -> str:  # 把诊断结果转成 JSON，方便脚本调用
    data = [  # 构造一个列表，每个元素是一个字典
        {
            "filename": d.filename,
            "size": d.size,
            "health": "ok" if d.ok else "broken",
            "identity": d.identity,
            "cause": d.cause,
            "symptom": d.symptom,
            "fixes": d.fixes,
        }
        for d in results
    ]
    return json.dumps(data, ensure_ascii=False, indent=2)  # ensure_ascii=False 保留中文，indent=2 缩进美化


def build_parser() -> argparse.ArgumentParser:  # 定义命令行参数解析器
    parser = argparse.ArgumentParser(  # 创建解析器
        prog="weight-doctor",  # 程序名
        description="模型权重文件诊断器：加载前识别坏文件，给出人话诊断和修复建议。",  # --help 显示的说明
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")  # --version 显示版本号

    sub = parser.add_subparsers(dest="command", required=True)  # 创建子命令组；required=True 表示必须选一个子命令
    check = sub.add_parser("check", help="诊断文件或目录")  # 添加 check 子命令
    check.add_argument("path", type=Path, help="要诊断的文件或目录")  # 位置参数：要检查的路径
    check.add_argument("--json", action="store_true", help="以 JSON 格式输出（方便脚本处理）")  # 开关参数：出现即为 True
    return parser  # 返回配置好的解析器


def main(argv: list[str] | None = None) -> int:  # 主函数；argv 允许传入自定义参数（测试用），返回退出码
    args = build_parser().parse_args(argv)  # 解析命令行参数
    target: Path = args.path  # 取出要检查的路径

    if not target.exists():  # 路径不存在
        print(f"错误: 路径不存在: {target}", file=sys.stderr)  # 错误信息写到标准错误流
        return 2  # 退出码 2 表示参数错误

    if target.is_dir():  # 如果是目录，扫描里面所有文件
        files = sorted(f for f in target.iterdir() if f.is_file())  # 只取文件，按名字排序
        if not files:  # 空目录
            print(f"错误: 目录里没有文件: {target}", file=sys.stderr)
            return 2
    else:  # 如果是单个文件
        files = [target]  # 包成只有一个元素的列表，统一处理

    results = [diagnose(f) for f in files]  # 对每个文件做诊断，收集结果

    if args.json:  # JSON 输出模式
        print(render_json(results))  # 打印 JSON
    else:  # 默认的文字输出模式
        for i, d in enumerate(results):  # 逐个打印诊断
            if i:  # 第一个之前不打印分隔线；i 为 0 时跳过
                print("-" * 50)  # 分隔线，区分多个文件
            print(render_text(d))  # 打印这个文件的诊断

    return 1 if any(not d.ok for d in results) else 0  # 有任何损坏文件就返回 1，全健康返回 0


if __name__ == "__main__":  # 直接运行本文件时才执行
    sys.exit(main())  # 把 main 的返回值作为退出码
