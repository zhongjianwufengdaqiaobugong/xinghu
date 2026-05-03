"""
掌上盘点 - 用户使用说明 PDF 生成脚本
使用 fpdf2 生成中文 PDF，支持截图插入
"""
import os
from fpdf import FPDF

SCREENSHOT_DIR = r"C:\Users\admin\Desktop\guide_screenshots"

class GuidePDF(FPDF):
    def __init__(self):
        super().__init__()
        # 使用系统中文字体
        font_path = r"C:\Windows\Fonts\msyh.ttc"
        self.add_font("msyh", "", font_path, uni=True)
        self.add_font("msyh", "B", r"C:\Windows\Fonts\msyhbd.ttc", uni=True)
        self.set_auto_page_break(auto=True, margin=20)

    def header(self):
        if self.page_no() > 1:
            self.set_font("msyh", "B", 9)
            self.set_text_color(150, 150, 150)
            self.cell(0, 8, "掌上盘点 - 使用说明", align="R")
            self.ln(4)
            self.set_draw_color(200, 200, 200)
            self.line(10, self.get_y(), 200, self.get_y())
            self.ln(6)

    def footer(self):
        self.set_y(-15)
        self.set_font("msyh", "", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f"- {self.page_no()} -", align="C")

    def add_title(self, text):
        self.set_font("msyh", "B", 22)
        self.set_text_color(30, 30, 30)
        self.cell(0, 15, text, align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(4)

    def add_subtitle(self, text):
        self.set_font("msyh", "", 11)
        self.set_text_color(100, 100, 100)
        self.cell(0, 8, text, align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def add_h1(self, text):
        self.ln(4)
        self.set_font("msyh", "B", 16)
        self.set_text_color(40, 40, 40)
        self.cell(0, 12, text, new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(60, 120, 200)
        self.set_line_width(0.6)
        self.line(10, self.get_y(), 80, self.get_y())
        self.set_line_width(0.2)
        self.ln(6)

    def add_h2(self, text):
        self.ln(2)
        self.set_font("msyh", "B", 13)
        self.set_text_color(50, 50, 50)
        self.cell(0, 10, text, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def add_body(self, text):
        self.set_font("msyh", "", 10)
        self.set_text_color(60, 60, 60)
        self.multi_cell(0, 7, text)
        self.ln(2)

    def add_bullet(self, text):
        self.set_font("msyh", "", 10)
        self.set_text_color(60, 60, 60)
        x = self.get_x()
        self.cell(8, 7, "\u2022")
        self.multi_cell(0, 7, text)
        self.ln(1)

    def add_numbered(self, num, text):
        self.set_font("msyh", "B", 10)
        self.set_text_color(60, 120, 200)
        self.cell(8, 7, f"{num}.")
        self.set_font("msyh", "", 10)
        self.set_text_color(60, 60, 60)
        self.multi_cell(0, 7, text)
        self.ln(1)

    def add_tip(self, text):
        self.set_fill_color(240, 248, 255)
        self.set_draw_color(60, 120, 200)
        x, y = self.get_x(), self.get_y()
        self.rect(10, y, 190, 14, style="DF")
        self.set_xy(14, y + 2)
        self.set_font("msyh", "", 9)
        self.set_text_color(40, 90, 160)
        self.multi_cell(182, 5, f"提示：{text}")
        self.set_y(y + 16)

    def add_screenshot_placeholder(self, label):
        """插入截图，如文件不存在则显示占位框"""
        filename = label + ".png"
        filepath = os.path.join(SCREENSHOT_DIR, filename)
        if os.path.exists(filepath):
            w = 170
            self.image(filepath, x=20, w=w)
            self.ln(4)
        else:
            self.set_fill_color(245, 245, 245)
            self.set_draw_color(200, 200, 200)
            y = self.get_y()
            self.rect(20, y, 170, 50, style="DF")
            self.set_xy(20, y + 18)
            self.set_font("msyh", "", 10)
            self.set_text_color(180, 180, 180)
            self.cell(170, 8, f"[ 截图: {label} ]", align="C")
            self.set_y(y + 54)


def generate():
    pdf = GuidePDF()

    # ==================== 封面 ====================
    pdf.add_page()
    pdf.ln(50)
    pdf.add_title("掌上盘点")
    pdf.add_subtitle("固定资产管理系统 - 使用说明")
    pdf.ln(10)
    pdf.set_font("msyh", "", 10)
    pdf.set_text_color(130, 130, 130)
    pdf.cell(0, 8, "版本: V1.0", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, "日期: 2026年4月", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(30)
    pdf.set_font("msyh", "", 9)
    pdf.set_text_color(160, 160, 160)
    pdf.cell(0, 8, "本文档面向组织管理员和盘点人员", align="C", new_x="LMARGIN", new_y="NEXT")

    # ==================== 目录 ====================
    pdf.add_page()
    pdf.add_h1("目录")
    toc = [
        "一、系统简介",
        "二、登录系统",
        "三、基础数据设置",
        "    3.1 区域管理",
        "    3.2 房间管理",
        "    3.3 人员管理",
        "    3.4 学生类别",
        "四、资产管理",
        "    4.1 逐条录入",
        "    4.2 批量导入",
        "    4.3 资产台账",
        "五、二维码打印",
        "六、盘点任务",
        "    6.1 创建任务",
        "    6.2 员工扫码盘点",
        "    6.3 查看盘点进度",
        "七、常见问题",
    ]
    for item in toc:
        pdf.set_font("msyh", "", 11 if not item.startswith("    ") else 10)
        pdf.set_text_color(60, 60, 60)
        pdf.cell(0, 8, item, new_x="LMARGIN", new_y="NEXT")

    # ==================== 一、系统简介 ====================
    pdf.add_page()
    pdf.add_h1("一、系统简介")
    pdf.add_body(
        "掌上盘点是一套基于二维码的固定资产管理系统，帮助单位快速完成资产登记、"
        "标签打印、定期盘点等工作。系统包含两个端：\n"
    )
    pdf.add_bullet("管理后台（电脑端）：管理员使用，负责资产录入、任务创建、数据导出等")
    pdf.add_bullet("移动端（手机端）：盘点人员使用，扫描二维码完成资产核实")
    pdf.ln(2)
    pdf.add_body("典型工作流程：")
    pdf.add_numbered(1, "管理员在后台设置服务队、小组、人员、学生类别等基础数据")
    pdf.add_numbered(2, "录入资产信息（支持逐条录入和 Excel 批量导入）")
    pdf.add_numbered(3, "打印二维码标签，粘贴到对应资产上")
    pdf.add_numbered(4, "创建盘点任务，分配给盘点人员")
    pdf.add_numbered(5, "盘点人员用手机扫码，逐一确认资产状态")
    pdf.add_numbered(6, "管理员在后台查看盘点进度和结果")

    # ==================== 二、登录系统 ====================
    pdf.add_page()
    pdf.add_h1("二、登录系统")
    pdf.add_body("在浏览器中打开管理后台地址，进入登录页面。")
    pdf.add_screenshot_placeholder("01_login")
    pdf.add_body("输入以下信息登录：")
    pdf.add_bullet("组织编码：由系统管理员分配的组织标识")
    pdf.add_bullet("用户名：管理员账号")
    pdf.add_bullet("密码：管理员密码")
    pdf.ln(2)
    pdf.add_tip("首次登录后请尽快修改默认密码。密码要求：至少8位，包含大小写字母和数字。")

    # ==================== 三、基础数据设置 ====================
    pdf.add_page()
    pdf.add_h1("三、基础数据设置")
    pdf.add_body("首次使用系统，需要先设置基础数据。建议按以下顺序操作：服务队 → 小组 → 人员 → 学生类别。")

    pdf.add_h2("3.1 区域管理")
    pdf.add_body(
        "区域是资产存放的大范围划分，例如「办公楼A」「仓库区」「教学楼」等。"
        "点击左侧菜单「区域管理」进入。"
    )
    pdf.add_screenshot_placeholder("03_areas")
    pdf.add_bullet("点击「新增区域」按钮，输入区域名称即可创建")
    pdf.add_bullet("支持编辑和删除（删除前需确保该区域下无房间）")

    pdf.add_h2("3.2 房间管理")
    pdf.add_body(
        "房间是区域下的具体位置，例如「301办公室」「一层仓库」。"
        "每个房间必须归属于一个区域。"
    )
    pdf.add_screenshot_placeholder("04_rooms")
    pdf.add_bullet("点击「新增小组」，选择所属服务队，填写小组编号和名称")
    pdf.add_bullet("小组编号建议使用年级+序号的格式，如「1-01」")

    pdf.add_h2("3.3 人员管理")
    pdf.add_body("录入本单位需要参与盘点的人员信息。")
    pdf.add_screenshot_placeholder("05_employees")
    pdf.add_bullet("点击「新增人员」，填写姓名、工号、手机号等信息")
    pdf.add_bullet("人员可作为家访任务的执行人")

    pdf.add_h2("3.4 学生类别")
    pdf.add_body("定义学生的分类，系统预设「小学生」「初中生」「高中生」三个类别，可根据需要自定义。")
    pdf.add_screenshot_placeholder("06_categories")
    pdf.add_bullet("点击「新增类别」，输入类别名称")
    pdf.add_bullet("合理的分类有助于后续资产统计和查询")

    # ==================== 四、资产管理 ====================
    pdf.add_page()
    pdf.add_h1("四、资产管理")

    pdf.add_h2("4.1 逐条录入")
    pdf.add_body("在「资产台账」页面，点击「新增资产」按钮，填写资产信息：")
    pdf.add_bullet("资产编码：系统自动生成或手动输入，每个资产唯一")
    pdf.add_bullet("资产名称：如「联想ThinkPad笔记本」")
    pdf.add_bullet("所属类别：从已创建的类别中选择")
    pdf.add_bullet("存放区域和房间：资产实际存放位置")
    pdf.add_bullet("使用人：资产的责任人")
    pdf.add_bullet("资产照片：拍照上传，便于核实（可选）")

    pdf.add_h2("4.2 批量导入")
    pdf.add_body("当资产数量较多时，推荐使用 Excel 批量导入。")
    pdf.add_screenshot_placeholder("10_batch_import")
    pdf.add_numbered(1, "在「批量导入」页面，下载 Excel 模板")
    pdf.add_numbered(2, "按模板格式填写资产数据")
    pdf.add_numbered(3, "上传填好的 Excel 文件")
    pdf.add_numbered(4, "系统自动解析并导入，导入结果会即时显示")
    pdf.ln(2)
    pdf.add_tip("导入前请确保区域、房间、类别等基础数据已创建，否则导入会失败。")

    pdf.add_h2("4.3 资产台账")
    pdf.add_body("「资产台账」页面可以查看所有已录入的资产，支持按区域、房间、类别等条件筛选。")
    pdf.add_screenshot_placeholder("07_assets")
    pdf.add_bullet("点击任意资产可查看详情、编辑信息或查看二维码")
    pdf.add_bullet("支持导出 Excel，包含资产信息和二维码")

    # ==================== 五、二维码打印 ====================
    pdf.add_page()
    pdf.add_h1("五、二维码打印")
    pdf.add_body("资产录入后，系统会自动为每个资产生成二维码。在「二维码打印」页面可以批量查看和打印。")
    pdf.add_screenshot_placeholder("09_qrcodes")
    pdf.add_numbered(1, "选择区域和房间进行筛选（可选）")
    pdf.add_numbered(2, "点击「打印二维码」按钮，弹出打印预览")
    pdf.add_numbered(3, "使用浏览器的打印功能输出到打印机或 PDF")
    pdf.add_numbered(4, "也可以点击「导出Excel」，下载包含二维码的 Excel 文件")
    pdf.ln(2)
    pdf.add_tip("建议使用标签打印机打印，将二维码标签粘贴到对应资产上。")

    # ==================== 六、盘点任务 ====================
    pdf.add_page()
    pdf.add_h1("六、盘点任务")

    pdf.add_h2("6.1 创建任务")
    pdf.add_body("在「任务管理」页面创建盘点任务。")
    pdf.add_screenshot_placeholder("08_tasks")
    pdf.add_numbered(1, "点击「新建任务」，填写任务名称和盘点范围")
    pdf.add_numbered(2, "选择需要盘点的区域或房间")
    pdf.add_numbered(3, "创建后系统生成任务二维码，分享给盘点人员")

    pdf.add_h2("6.2 员工扫码盘点")
    pdf.add_body("盘点人员使用手机操作：")
    pdf.add_numbered(1, "用手机浏览器扫描任务二维码，进入盘点页面")
    pdf.add_numbered(2, "输入姓名和工号进行身份确认")
    pdf.add_numbered(3, "逐一扫描资产上的二维码标签")
    pdf.add_numbered(4, "确认资产状态（正常/异常/缺失），可拍照和备注")
    pdf.add_numbered(5, "所有资产扫描完毕后提交盘点结果")
    pdf.ln(2)
    pdf.add_tip("盘点过程中数据实时上传，即使中途退出也不会丢失已扫描的记录。")

    pdf.add_h2("6.3 查看盘点进度")
    pdf.add_body("管理员在后台可以实时查看每个任务的盘点进度，包括：")
    pdf.add_bullet("已盘点/未盘点/异常资产数量")
    pdf.add_bullet("每个盘点人员的完成情况")
    pdf.add_bullet("异常资产的详细信息和照片")

    # ==================== 七、常见问题 ====================
    pdf.add_page()
    pdf.add_h1("七、常见问题")
    pdf.ln(2)

    pdf.add_h2("Q: 忘记密码怎么办？")
    pdf.add_body("请联系系统管理员重置密码。")

    pdf.add_h2("Q: 二维码扫不出来？")
    pdf.add_body(
        "请确认：\n"
        "1. 二维码标签是否清晰完整，无破损或遮挡\n"
        "2. 手机摄像头是否正常，光线是否充足\n"
        "3. 使用手机自带相机或浏览器扫码功能"
    )

    pdf.add_h2("Q: 批量导入报错？")
    pdf.add_body(
        "常见原因：\n"
        "1. Excel 格式不符合模板要求\n"
        "2. 区域、房间、类别等基础数据尚未创建\n"
        "3. 资产编码重复"
    )

    pdf.add_h2("Q: 盘点过程中手机没网了？")
    pdf.add_body("恢复网络连接后重新打开盘点页面，之前已提交的扫描记录不会丢失。")

    pdf.add_h2("Q: 一个资产被多人重复扫描？")
    pdf.add_body("系统会记录最后一次扫描结果，以最新的为准。")

    # ==================== 保存 ====================
    output_path = r"C:\Users\admin\Desktop\掌上盘点_使用说明.pdf"
    pdf.output(output_path)
    print(f"PDF 已生成: {output_path}")


if __name__ == "__main__":
    generate()
