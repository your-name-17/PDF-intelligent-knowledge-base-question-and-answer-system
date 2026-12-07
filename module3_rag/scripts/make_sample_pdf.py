"""生成一份中文「员工手册」示例 PDF，供 RAG 验收使用。"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent

PAGES = [
    {
        "title": "星河科技员工手册（节选）",
        "body": [
            "第一章 总则",
            "本手册适用于星河科技全体正式员工与试用期员工。",
            "公司倡导诚信、协作、持续学习的文化，员工应遵守国家法律法规及公司制度。",
            "如本手册与最新制度冲突，以人力资源部发布的最新通知为准。",
            "咨询渠道：人力资源部邮箱 hr@xinghe.example，办公地点 A 座 3 楼。",
        ],
    },
    {
        "title": "第二章 工作时间与考勤",
        "body": [
            "标准工时为每周五天，每天 8 小时。核心工作时段为 10:00 至 16:00。",
            "弹性到岗时间：09:00 至 10:30；弹性离岗时间：18:00 至 19:30。",
            "迟到超过 30 分钟记为迟到一次；一个月累计迟到 3 次，将进行书面提醒。",
            "因公外出需提前在 OA 系统提交外出申请，并抄送直属主管。",
            "远程办公需经部门负责人审批，每周原则上不超过两天。",
        ],
    },
    {
        "title": "第三章 休假制度",
        "body": [
            "带薪年假：入职满 1 年不足 10 年的员工，每年享有 5 天带薪年假；",
            "入职满 10 年不足 20 年的员工，每年享有 10 天带薪年假；",
            "入职满 20 年的员工，每年享有 15 天带薪年假。",
            "年假最长一次连续申请不得超过 10 个工作日，特殊情况需副总裁批准。",
            "病假需提供二级及以上医院证明。事假需提前 1 个工作日申请。",
            "婚假 10 天，产假按国家与地方规定执行，陪产假 15 天。",
        ],
    },
    {
        "title": "第四章 报销与差旅",
        "body": [
            "差旅交通：高铁默认二等座，飞机默认经济舱；升级需提前审批。",
            "住宿标准：一线城市每晚不超过 600 元，其他城市不超过 450 元。",
            "餐饮补贴：一线城市每天 120 元，其他城市每天 100 元，凭票报销。",
            "报销材料需在事项结束后 15 个自然日内提交，逾期需说明原因。",
            "单笔超过 5000 元的费用，除部门审批外，还需财务经理复核。",
        ],
    },
    {
        "title": "第五章 信息安全",
        "body": [
            "禁止将客户数据、源代码、未公开财报通过个人网盘或私人邮箱外传。",
            "公司电脑需开启磁盘加密，锁屏时间不得超过 5 分钟。",
            "发现钓鱼邮件或账号异常，应立即报告信息安全组 security@xinghe.example。",
            "离职时需归还门禁卡、电脑、密钥，并完成账号权限回收确认单。",
            "违反信息安全制度且造成重大损失的，公司将依法追责。",
        ],
    },
]


def build_sample_pdf(out_path: Path | None = None) -> Path:
    out = out_path or (ROOT / "data" / "sample_handbook.pdf")
    out.parent.mkdir(parents=True, exist_ok=True)

    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    c = canvas.Canvas(str(out), pagesize=A4)
    width, height = A4

    for page in PAGES:
        y = height - 72
        c.setFont("STSong-Light", 16)
        c.drawString(72, y, page["title"])
        y -= 36
        c.setFont("STSong-Light", 12)
        for line in page["body"]:
            for wrapped in _wrap(line, 28):
                if y < 72:
                    c.showPage()
                    y = height - 72
                    c.setFont("STSong-Light", 12)
                c.drawString(72, y, wrapped)
                y -= 22
        c.showPage()

    c.save()
    return out


def _wrap(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    lines: list[str] = []
    start = 0
    while start < len(text):
        lines.append(text[start : start + max_chars])
        start += max_chars
    return lines


if __name__ == "__main__":
    path = build_sample_pdf()
    print(path)
