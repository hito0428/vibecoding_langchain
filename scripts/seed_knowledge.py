"""
生成演示用电商知识库文档（4 种格式：txt / md / xlsx / docx）并入库

用途：
1. 开发阶段快速验证 RAG 流水线（不用等真实文档）
2. 答辩演示前准备演示数据（PDF 建议用真实商品文档上传测试）

用法：在项目根目录执行
    .venv\\Scripts\\python.exe scripts\\seed_knowledge.py
"""
import sys
from pathlib import Path

# 把项目根目录加入模块搜索路径
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import UPLOAD_DIR  # noqa: E402
from backend.database import get_conn  # noqa: E402
from backend.services.document_service import ingest_and_process  # noqa: E402

# ============================================================
# 演示内容：虚构电商店铺"星辰生活馆"的商品资料
# ============================================================
MD_DOC = """# 星辰生活馆 · 商品目录

## 1. 星辰真空保温杯 XC-BWB-001
- 价格：89.9 元
- 容量：500ml；内胆材质：316 不锈钢
- 保温效果：95℃ 热水 6 小时保持 60℃ 以上，24 小时保持 40℃ 以上
- 卖点：一键开盖、防漏设计、杯身可定制刻字
- 颜色：雾蓝、樱粉、曜石黑

## 2. 星辰无线蓝牙耳机 XC-BT-002
- 价格：199 元
- 蓝牙版本：5.3；续航：单次 8 小时，配合充电仓共 30 小时
- 卖点：主动降噪、低延迟游戏模式、IPX5 防水
- 附赠：三副不同尺寸耳塞

## 3. 星辰智能护眼台灯 XC-TD-003
- 价格：159 元
- 光源：无频闪 LED；色温三档可调（3000K / 4000K / 5000K）
- 卖点：触控调光、定时休息提醒、USB 供电
"""

TXT_DOC = """星辰生活馆 · 售后服务政策

一、退换货政策
1. 支持 7 天无理由退货：商品未使用、包装完好即可申请，运费由买家承担。
2. 15 天内出现质量问题可换货，运费由本店承担。
3. 定制刻字商品（如刻字保温杯）不支持无理由退货。

二、保修政策
1. 所有商品自签收之日起保修一年。
2. 保修期内非人为损坏，免费维修或换新。
3. 人为损坏（进水、摔坏、私自拆修）不在保修范围。

三、发货与物流
1. 48 小时内发货，默认中通/圆通快递。
2. 满 99 元包邮，不满 99 元运费 6 元；新疆、西藏等偏远地区除外。

四、发票
支持开具电子发票，确认收货后联系客服提供抬头即可。
"""

XLSX_ROWS = [
    ("商品名称", "型号", "价格(元)", "库存(件)", "核心卖点"),
    ("真空保温杯", "XC-BWB-001", 89.9, 320, "24小时保温"),
    ("无线蓝牙耳机", "XC-BT-002", 199, 156, "主动降噪"),
    ("智能护眼台灯", "XC-TD-003", 159, 208, "无频闪护眼"),
    ("便携榨汁杯", "XC-JZ-004", 129, 95, "USB充电"),
    ("折叠晴雨伞", "XC-S-005", 49.9, 500, "晴雨两用"),
]

DOCX_DOC = """星辰生活馆 · 商品使用说明

【真空保温杯使用说明】
1. 首次使用前请用温水加中性洗涤剂清洗，再以清水冲净。
2. 装入饮品请勿过满，建议低于杯口 2 厘米，以免开盖时溢出。
3. 请勿盛装干冰、碳酸饮料；请勿放入微波炉加热。
4. 长时间不使用请清洗晾干后存放。

【蓝牙耳机使用说明】
1. 首次使用将耳机放入充电仓，开盖即进入配对模式。
2. 在手机蓝牙列表中选择"XC-BT-002"完成连接，后续开盖自动回连。
3. 充电仓指示灯：红色=充电中，绿色=已充满。

【常见问题】
问：保温杯保温多久？答：95℃ 热水 6 小时后仍在 60℃ 以上。
问：耳机保修期多久？答：自签收之日起保修一年。
"""


def build_docs() -> list[tuple[str, str, Path]]:
    """生成演示文件，返回 [(文件名, 格式, 路径), ...]"""
    paths = []
    p1 = UPLOAD_DIR / "商品目录.md"
    p1.write_text(MD_DOC, encoding="utf-8")
    paths.append((p1.name, "md", p1))

    p2 = UPLOAD_DIR / "售后服务政策.txt"
    p2.write_text(TXT_DOC, encoding="utf-8")
    paths.append((p2.name, "txt", p2))

    from openpyxl import Workbook

    p3 = UPLOAD_DIR / "商品清单.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "商品清单"
    for row in XLSX_ROWS:
        ws.append(row)
    wb.save(str(p3))
    paths.append((p3.name, "xlsx", p3))

    from docx import Document

    p4 = UPLOAD_DIR / "使用说明.docx"
    doc = Document()
    for line in DOCX_DOC.split("\n"):
        if line.strip():
            doc.add_paragraph(line.strip())
    doc.save(str(p4))
    paths.append((p4.name, "docx", p4))

    return paths


def main():
    # 管理员 id（预置账号 admin 的 id 为 1）
    admin_id = 1
    for filename, ftype, path in build_docs():
        # 同名文档已存在则跳过，避免重复入库
        with get_conn() as conn:
            exists = conn.execute(
                "SELECT id FROM documents WHERE filename = ? AND status = 'ready'", (filename,)
            ).fetchone()
        if exists:
            print(f"跳过（已存在）：{filename}")
            continue
        doc_id = ingest_and_process(filename, path, ftype, uploaded_by=admin_id)
        print(f"已入库：{filename}（文档 id={doc_id}）")
    print("\n演示知识库准备完成！现在可以用这些内容提问，例如：")
    print('  · "保温杯多少钱？"')
    print('  · "耳机保修多久？"')
    print('  · "哪些商品参加包邮？"')


if __name__ == "__main__":
    main()
