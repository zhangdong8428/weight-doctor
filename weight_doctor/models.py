"""数据模型：诊断结果长什么样。"""

from dataclasses import dataclass, field  # dataclass 自动生成初始化方法；field 用来给列表字段设默认值
from enum import Enum  # 枚举：把取值限定在固定几个选项里


class Health(Enum):  # 健康状态只有两种：健康、损坏
    HEALTHY = "healthy"
    BROKEN = "broken"


@dataclass
class Diagnosis:  # 一次诊断的完整结论
    filename: str  # 文件名
    size: int  # 文件字节数
    health: Health  # 健康还是损坏
    identity: str  # 文件真实身份，比如"HTML 错误页"、"Git LFS 指针"
    cause: str = ""  # 根因：为什么会这样
    symptom: str = ""  # 如果用户硬要加载，会看到什么报错
    fixes: list[str] = field(default_factory=list)  # 修复建议列表；default_factory 避免多个对象共享同一个列表

    @property  # 装饰器：把方法变成"属性"，用起来像字段一样，不用加括号
    def ok(self) -> bool:  # 判断是否健康，返回 True/False
        return self.health is Health.HEALTHY  # is 用于比较枚举成员
