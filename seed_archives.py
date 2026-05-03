"""为9名学生随机填充完整成长档案数据。
包括: 基本信息、家访记录、评估记录(含答题明细)、风险画像。
在服务器执行: cd /opt/xinghu/backend && sudo -u xinghu venv/bin/python3 seed_archives.py
"""
import sys, json, random
sys.path.insert(0, ".")
from datetime import date, datetime, timedelta
from app.database import get_tenant_session
from app.models.tenant import (
    Asset, StudentProfile, FamilyBackground,
    AssessmentDimension, AssessmentItem,
    AssessmentRecord, AssessmentAnswer, StudentRiskProfile,
)

DB_NAME = "xh_test001"
Session = get_tenant_session(DB_NAME)
db = Session()

# ===== 查询基础数据 =====
assets = db.query(Asset).filter(Asset.is_active == 1).order_by(Asset.id).all()
print(f"找到 {len(assets)} 名学生")

dims = db.query(AssessmentDimension).filter(AssessmentDimension.status == 1).order_by(AssessmentDimension.sort_order).all()
dim_map = {d.id: d for d in dims}
all_items = db.query(AssessmentItem).filter(AssessmentItem.status == 1).order_by(AssessmentItem.sort_order).all()
items_by_dim = {}
for item in all_items:
    items_by_dim.setdefault(item.dimension_id, []).append(item)

print(f"评估维度: {len(dims)}, 总题目: {len(all_items)}")

# ===== 清理旧数据（重新填充）=====
print("清理旧数据...")
# 按外键依赖顺序删除：先清除引用方
db.query(StudentRiskProfile).delete()
db.query(AssessmentAnswer).delete()
db.query(AssessmentRecord).delete()
db.query(StudentProfile).delete()
db.query(FamilyBackground).delete()
db.commit()
print("旧数据已清理")

# ===== 学生档案预设 =====
# 为每个学生定义个性化的档案数据
STUDENT_DATA = {
    2: {  # 张明轩 - 小学生, 低风险
        "gender": "男", "birth_date": date(2015, 3, 12), "grade": "四年级",
        "school_name": "阳光小学", "is_enrolled": "在读", "height": "138cm",
        "residence": "城区-幸福路社区", "contact_info": "妈妈 李芳 138xxxx5521",
        "family_members": "父母+本人", "personality": "开朗自信",
        "hobbies": "喜欢踢足球、看动漫",
        "first_aid_date": date(2024, 9, 1), "aid_years": "2年", "aid_status": "资助中",
        "family": {
            "family_structure": "双亲家庭，父母均在身边",
            "parents_occupation": "父亲：工厂工人；母亲：超市收银员",
            "economic_status": "家庭月收入约6000元，基本温饱",
            "main_difficulties": "经济压力较大，学习辅导资源有限",
            "housing": "租房，两室一厅",
            "caregiver": "母亲为主要照顾者",
            "family_support": "邻里关系一般，亲戚偶有帮助",
            "family_education": "父母初中学历",
        },
        "risk_profile": "low",  # 低风险
        "risk_bias": (2.0, 3.5),   # 风险因素评分区间(1-5)
        "prot_bias": (3.5, 5.0),   # 韧性因素评分区间
    },
    3: {  # 李思涵 - 小学生, 中风险
        "gender": "女", "birth_date": date(2014, 7, 25), "grade": "五年级",
        "school_name": "育才小学", "is_enrolled": "在读", "height": "142cm",
        "residence": "城郊-李庄村", "contact_info": "奶奶 李秀英 150xxxx3387",
        "family_members": "奶奶+本人+弟弟", "personality": "安静内向，懂事体贴",
        "hobbies": "喜欢读书、折纸",
        "first_aid_date": date(2023, 3, 1), "aid_years": "3年", "aid_status": "资助中",
        "family": {
            "family_structure": "留守儿童，父母在外打工，由奶奶照顾",
            "parents_occupation": "父亲：建筑工地；母亲：服装厂",
            "economic_status": "家庭月收入约4000元，需要抚养两个孩子",
            "main_difficulties": "留守状态，缺少父母陪伴；学习无人辅导",
            "health_issues": "奶奶有高血压，偶尔住院",
            "housing": "自建房，条件一般",
            "caregiver": "奶奶（68岁）",
            "family_support": "村里有互助组，但距离学校较远",
            "siblings_info": "弟弟5岁，也由奶奶带",
            "family_education": "奶奶小学文化，无法辅导功课",
        },
        "risk_profile": "medium",
        "risk_bias": (2.5, 4.0),
        "prot_bias": (2.5, 4.0),
    },
    4: {  # 王子涵 - 小学生, 高风险
        "gender": "男", "birth_date": date(2015, 11, 8), "grade": "四年级",
        "school_name": "希望小学", "is_enrolled": "在读", "height": "132cm",
        "residence": "山区-王家沟", "contact_info": "伯父 王建国 137xxxx2290",
        "family_members": "伯父伯母+堂兄+本人", "personality": "谨慎敏感，不太自信",
        "hobbies": "喜欢画画、拼积木",
        "first_aid_date": date(2023, 9, 1), "aid_years": "3年", "aid_status": "资助中",
        "family": {
            "family_structure": "父亲去世，母亲改嫁离开，由伯父家收养",
            "parents_occupation": "伯父：种地+零工",
            "economic_status": "家庭月收入约2500元，经济困难",
            "main_difficulties": "父亲因车祸去世，母亲改嫁后失联；伯父家也不宽裕，寄人篱下感明显",
            "emergencies": "2022年父亲车祸去世",
            "health_issues": "营养不良，体检时体重偏轻",
            "housing": "伯父家自建房，与堂兄共住一间",
            "caregiver": "伯母（但照顾重心在自己孩子）",
            "family_support": "村委有关注，但实际帮助有限",
            "family_education": "伯父初中辍学",
        },
        "risk_profile": "high",
        "risk_bias": (3.0, 5.0),
        "prot_bias": (1.5, 3.0),
    },
    5: {  # 刘雨桐 - 初中生, 低风险
        "gender": "女", "birth_date": date(2012, 5, 18), "grade": "初一",
        "school_name": "新华中学", "is_enrolled": "在读", "height": "155cm",
        "residence": "城区-建设路社区", "contact_info": "妈妈 张慧 139xxxx7712",
        "family_members": "父母+姐姐+本人", "personality": "开朗活泼，乐观向上",
        "hobbies": "喜欢画画、唱歌",
        "first_aid_date": date(2025, 1, 1), "aid_years": "1年", "aid_status": "资助中",
        "family": {
            "family_structure": "双亲家庭，姐姐在读大学",
            "parents_occupation": "父亲：出租车司机；母亲：家政服务",
            "economic_status": "家庭月收入约7000元，姐姐大学学费压力大",
            "main_difficulties": "姐姐大学学费是主要经济负担",
            "housing": "自购商品房，两室一厅",
            "caregiver": "父母共同照顾",
            "family_support": "社区有课后辅导班",
            "siblings_info": "姐姐大二，成绩优秀有奖学金",
            "family_education": "父母高中学历",
        },
        "risk_profile": "low",
        "risk_bias": (1.5, 3.0),
        "prot_bias": (3.5, 5.0),
    },
    6: {  # 陈梓萱 - 初中生, 中风险（趋势恶化）
        "gender": "女", "birth_date": date(2011, 9, 3), "grade": "初二",
        "school_name": "新华中学", "is_enrolled": "在读", "height": "158cm",
        "residence": "城区-工业园区宿舍", "contact_info": "妈妈 陈丽 186xxxx4403",
        "family_members": "母亲+本人", "personality": "沉默寡言，情绪低落",
        "hobbies": "喜欢写日记、听音乐",
        "first_aid_date": date(2024, 3, 1), "aid_years": "2年", "aid_status": "资助中",
        "family": {
            "family_structure": "单亲家庭，父母离异，随母亲生活",
            "parents_occupation": "母亲：工厂流水线工人（三班倒）",
            "economic_status": "家庭月收入约3500元，仅靠母亲工资",
            "main_difficulties": "母亲三班倒无暇照顾；父亲离婚后很少联系；青春期情绪波动大",
            "housing": "工厂提供的单间宿舍",
            "caregiver": "母亲（但经常不在家）",
            "family_support": "社区妇联有定期走访",
            "family_education": "母亲初中学历",
        },
        "risk_profile": "medium",
        "risk_bias": (3.0, 4.5),
        "prot_bias": (2.0, 3.5),
        "trend_worsen": True,  # 趋势恶化标记
    },
    7: {  # 杨浩然 - 初中生, 高风险
        "gender": "男", "birth_date": date(2011, 12, 20), "grade": "初二",
        "school_name": "镇中学", "is_enrolled": "在读", "height": "165cm",
        "residence": "乡镇-杨家村", "contact_info": "爷爷 杨德贵 152xxxx8871",
        "family_members": "爷爷+本人", "personality": "倔强独立，不善表达",
        "hobbies": "喜欢打篮球、看小说",
        "first_aid_date": date(2023, 9, 1), "aid_years": "3年", "aid_status": "资助中",
        "family": {
            "family_structure": "事实孤儿，母亲生产时去世，父亲后来精神异常被送医，由爷爷抚养",
            "parents_occupation": "爷爷：退休农民，靠低保和养老金",
            "economic_status": "月收入约1500元（低保+养老金），极度困难",
            "main_difficulties": "事实孤儿；爷爷年迈体弱(78岁)；经济极困难；缺乏情感支持",
            "emergencies": "父亲2021年被诊断精神分裂症住院",
            "health_issues": "爷爷有心脏病和关节炎，自理能力下降",
            "housing": "老旧土坯房，冬天漏风",
            "caregiver": "爷爷（78岁，身体每况愈下）",
            "family_support": "民政部门有低保，但精神关怀不够",
            "family_education": "爷爷文盲",
        },
        "risk_profile": "critical",
        "risk_bias": (3.5, 5.0),
        "prot_bias": (1.0, 2.5),
    },
    8: {  # 赵诗琪 - 高中生, 低风险
        "gender": "女", "birth_date": date(2009, 2, 14), "grade": "高一",
        "school_name": "第一中学", "is_enrolled": "在读", "height": "162cm",
        "residence": "城区-文化路社区", "contact_info": "爸爸 赵强 135xxxx6601",
        "family_members": "父母+弟弟+本人", "personality": "文静踏实，责任感强",
        "hobbies": "喜欢阅读、弹古筝",
        "first_aid_date": date(2024, 9, 1), "aid_years": "2年", "aid_status": "资助中",
        "family": {
            "family_structure": "双亲家庭，弟弟上小学",
            "parents_occupation": "父亲：个体修车店；母亲：全职妈妈",
            "economic_status": "家庭月收入约5500元，供两个孩子上学有压力",
            "main_difficulties": "修车店收入不稳定，高中费用增加",
            "housing": "自有平房，三室",
            "caregiver": "母亲全职照顾",
            "family_support": "亲戚之间关系良好，互有走动",
            "siblings_info": "弟弟8岁，上二年级",
            "family_education": "父亲中专学历，母亲高中学历",
        },
        "risk_profile": "low",
        "risk_bias": (1.5, 2.5),
        "prot_bias": (4.0, 5.0),
    },
    9: {  # 黄俊杰 - 高中生, 中风险（改善趋势）
        "gender": "男", "birth_date": date(2008, 8, 30), "grade": "高二",
        "school_name": "第二中学", "is_enrolled": "在读", "height": "172cm",
        "residence": "城郊-黄庄", "contact_info": "妈妈 黄美华 158xxxx1109",
        "family_members": "母亲+继父+本人+同母异父妹妹", "personality": "淡然内敛，不爱说话",
        "hobbies": "喜欢跑步、打游戏",
        "first_aid_date": date(2023, 3, 1), "aid_years": "3年", "aid_status": "资助中",
        "family": {
            "family_structure": "重组家庭，母亲再婚，有同母异父妹妹",
            "parents_occupation": "继父：货车司机；母亲：小饭馆帮工",
            "economic_status": "家庭月收入约5000元，但继父会优先自己女儿",
            "main_difficulties": "与继父关系紧张；对重组家庭有排斥感；学业压力大",
            "housing": "继父名下商品房，三室一厅",
            "caregiver": "母亲照顾但受继父影响",
            "family_support": "学校班主任比较关注，有定期谈心",
            "siblings_info": "同母异父妹妹4岁",
            "family_education": "母亲初中学历，继父高中学历",
        },
        "risk_profile": "medium",
        "risk_bias": (2.5, 4.0),
        "prot_bias": (2.5, 4.0),
        "trend_improve": True,  # 趋势改善标记
    },
    10: {  # 周欣怡 - 高中生, 高风险
        "gender": "女", "birth_date": date(2009, 6, 5), "grade": "高一",
        "school_name": "第一中学", "is_enrolled": "在读", "height": "156cm",
        "residence": "乡镇-周家湾", "contact_info": "姑姑 周秀梅 131xxxx9903",
        "family_members": "姑姑+姑父+表哥+本人", "personality": "敏感脆弱，自卑内向",
        "hobbies": "喜欢画画、写诗",
        "first_aid_date": date(2023, 9, 1), "aid_years": "3年", "aid_status": "资助中",
        "family": {
            "family_structure": "父亲服刑，母亲出走失联，寄养在姑姑家",
            "parents_occupation": "姑父：镇上开杂货店",
            "economic_status": "姑姑家月收入约4500元，加上本人生活费有压力",
            "main_difficulties": "父亲服刑带来极大心理阴影；有过自伤行为；同学知道家庭情况后有歧视",
            "emergencies": "2022年父亲因诈骗罪入狱（刑期5年）",
            "health_issues": "曾有自伤行为，已接受过心理干预",
            "housing": "姑姑家自建房，有独立小间",
            "caregiver": "姑姑（比较关心但不知道如何心理疏导）",
            "family_support": "学校心理老师定期关注；民政有临时救助",
            "siblings_info": "表哥上大学",
            "family_education": "姑姑高中学历",
        },
        "risk_profile": "high",
        "risk_bias": (3.0, 5.0),
        "prot_bias": (1.5, 3.5),
    },
}

# ===== 工具函数 =====

def rand_score(low, high):
    """在指定区间生成随机整数评分(1-5)"""
    return max(1, min(5, round(random.uniform(low, high))))

def calc_scores(answers_map, db_session):
    """复用评分计算逻辑, answers_map: {item_id: score}"""
    risk_w_sum, risk_w_total = 0.0, 0.0
    prot_w_sum, prot_w_total = 0.0, 0.0
    dim_scores_raw = {}

    for item_id, score in answers_map.items():
        item = next((i for i in all_items if i.id == item_id), None)
        if not item:
            continue
        dim = dim_map.get(item.dimension_id)
        if not dim:
            continue
        effective = float(score)
        if item.is_reverse:
            effective = item.score_max + item.score_min - score
        if dim.id not in dim_scores_raw:
            dim_scores_raw[dim.id] = {"total": 0, "max": 0, "dim": dim}
        dim_scores_raw[dim.id]["total"] += effective
        dim_scores_raw[dim.id]["max"] += item.score_max

    for did, raw in dim_scores_raw.items():
        dim = raw["dim"]
        if raw["max"] == 0:
            continue
        normalized = raw["total"] / raw["max"] * 100
        if dim.category == "risk":
            risk_w_sum += normalized * dim.weight
            risk_w_total += dim.weight
        else:
            prot_w_sum += normalized * dim.weight
            prot_w_total += dim.weight

    risk = round(risk_w_sum / risk_w_total, 1) if risk_w_total > 0 else 0
    prot = round(prot_w_sum / prot_w_total, 1) if prot_w_total > 0 else 0
    composite = round(risk - prot * 0.6, 1)
    if composite < 20:
        level = "low"
    elif composite < 40:
        level = "medium"
    elif composite < 60:
        level = "high"
    else:
        level = "critical"
    return risk, prot, composite, level

# ===== 填充数据 =====

ASSESSOR_NAMES = ["张老师", "李老师", "王老师", "刘志愿者", "陈社工"]

for asset in assets:
    data = STUDENT_DATA.get(asset.id)
    if not data:
        print(f"  跳过 asset_id={asset.id}({asset.name})，无预设数据")
        continue

    print(f"\n--- 填充 {asset.name}(ID:{asset.id}) ---")

    # 1. 基本信息
    profile = StudentProfile(
        asset_id=asset.id,
        gender=data["gender"],
        birth_date=data["birth_date"],
        height=data["height"],
        hobbies=data.get("hobbies"),
        grade=data["grade"],
        school_name=data["school_name"],
        is_enrolled=data["is_enrolled"],
        residence=data["residence"],
        contact_info=data["contact_info"],
        family_members=data["family_members"],
        personality=data.get("personality"),
        first_aid_date=data.get("first_aid_date"),
        aid_years=data.get("aid_years"),
        aid_status=data.get("aid_status"),
    )
    db.add(profile)
    print(f"  [+] 基本信息: {data['gender']}, {data['grade']}, {data['school_name']}")

    # 2. 家访记录 (1-2条)
    fam = data["family"]
    bg1_date = date(2024, 9, 15) + timedelta(days=random.randint(0, 15))
    bg1 = FamilyBackground(
        asset_id=asset.id,
        recorder_name=random.choice(ASSESSOR_NAMES),
        visit_date=bg1_date,
        family_structure=fam.get("family_structure"),
        parents_occupation=fam.get("parents_occupation"),
        economic_status=fam.get("economic_status"),
        main_difficulties=fam.get("main_difficulties"),
        health_issues=fam.get("health_issues"),
        emergencies=fam.get("emergencies"),
        housing=fam.get("housing"),
        caregiver=fam.get("caregiver"),
        family_support=fam.get("family_support"),
        siblings_info=fam.get("siblings_info"),
        family_education=fam.get("family_education"),
    )
    db.add(bg1)
    print(f"  [+] 家访记录 #1: {bg1_date}")

    # 高风险学生加第二条家访记录（体现变化）
    if data["risk_profile"] in ("high", "critical"):
        bg2_date = date(2025, 3, 10) + timedelta(days=random.randint(0, 20))
        bg2 = FamilyBackground(
            asset_id=asset.id,
            recorder_name=random.choice(ASSESSOR_NAMES),
            visit_date=bg2_date,
            family_structure=fam.get("family_structure"),
            parents_occupation=fam.get("parents_occupation"),
            economic_status=fam.get("economic_status", "") + "；近期经济状况进一步恶化" if fam.get("economic_status") else None,
            main_difficulties=fam.get("main_difficulties"),
            health_issues=fam.get("health_issues"),
            emergencies=fam.get("emergencies"),
            housing=fam.get("housing"),
            caregiver=fam.get("caregiver"),
            family_support=fam.get("family_support"),
            family_education=fam.get("family_education"),
        )
        db.add(bg2)
        print(f"  [+] 家访记录 #2: {bg2_date}")

    db.flush()

    # 3. 评估记录 (2-3次)
    risk_lo, risk_hi = data["risk_bias"]
    prot_lo, prot_hi = data["prot_bias"]

    num_assessments = 3 if data["risk_profile"] in ("high", "critical", "medium") else 2
    base_date = datetime(2024, 10, 1, 10, 0, 0)

    last_record = None
    for assess_idx in range(num_assessments):
        assess_date = base_date + timedelta(days=assess_idx * 60 + random.randint(0, 14))

        # 趋势恶化：后续评估风险分上升
        r_lo, r_hi = risk_lo, risk_hi
        p_lo, p_hi = prot_lo, prot_hi

        if data.get("trend_worsen") and assess_idx > 0:
            r_lo = min(r_lo + 0.5 * assess_idx, 4.5)
            r_hi = min(r_hi + 0.3 * assess_idx, 5.0)
            p_hi = max(p_hi - 0.3 * assess_idx, 1.5)

        if data.get("trend_improve") and assess_idx > 0:
            r_hi = max(r_hi - 0.4 * assess_idx, 1.5)
            p_lo = min(p_lo + 0.4 * assess_idx, 4.0)

        answers_map = {}
        for item in all_items:
            dim = dim_map[item.dimension_id]
            if dim.category == "risk":
                answers_map[item.id] = rand_score(r_lo, r_hi)
            else:
                answers_map[item.id] = rand_score(p_lo, p_hi)

        risk_score, prot_score, composite, risk_level = calc_scores(answers_map, db)

        record = AssessmentRecord(
            asset_id=asset.id,
            assessor_name=random.choice(ASSESSOR_NAMES),
            assessor_role=random.choice(["admin", "employee"]),
            assessment_type=random.choice(["home_visit", "standalone"]),
            risk_total_score=risk_score,
            protective_total_score=prot_score,
            composite_score=composite,
            auto_risk_level=risk_level,
            notes=f"第{assess_idx + 1}次评估",
            total_items=len(all_items),
            answered_count=len(all_items),
            is_active=1,
            created_at=assess_date,
        )
        db.add(record)
        db.flush()

        for item_id, score in answers_map.items():
            item = next(i for i in all_items if i.id == item_id)
            effective = float(score)
            if item.is_reverse:
                effective = item.score_max + item.score_min - score
            answer = AssessmentAnswer(
                record_id=record.id,
                item_id=item_id,
                score=score,
                effective_score=effective,
                created_at=assess_date,
            )
            db.add(answer)

        print(f"  [+] 评估#{assess_idx+1}: 风险={risk_score} 韧性={prot_score} 综合={composite} 等级={risk_level} ({assess_date.strftime('%Y-%m-%d')})")
        last_record = record

    db.flush()

    # 4. 风险画像汇总
    # 趋势预警计算
    recent = db.query(AssessmentRecord).filter(
        AssessmentRecord.asset_id == asset.id, AssessmentRecord.is_active == 1
    ).order_by(AssessmentRecord.created_at.desc()).limit(2).all()

    warnings = []
    if len(recent) >= 2:
        def _dim_scores_for(rec):
            ans_list = db.query(AssessmentAnswer).filter(AssessmentAnswer.record_id == rec.id).all()
            dim_raw = {}
            for a in ans_list:
                item = next((i for i in all_items if i.id == a.item_id), None)
                if not item:
                    continue
                dim = dim_map.get(item.dimension_id)
                if not dim or dim.category != "risk":
                    continue
                if dim.code not in dim_raw:
                    dim_raw[dim.code] = {"total": 0, "max": 0}
                dim_raw[dim.code]["total"] += a.effective_score
                dim_raw[dim.code]["max"] += item.score_max
            return {k: round(v["total"] / v["max"] * 100, 1) if v["max"] > 0 else 0 for k, v in dim_raw.items()}

        latest_dims = _dim_scores_for(recent[0])
        prev_dims = _dim_scores_for(recent[1])
        for dim_code, latest_val in latest_dims.items():
            prev_val = prev_dims.get(dim_code)
            if prev_val is not None and (latest_val - prev_val) >= 8:
                warnings.append(dim_code)

    rp = StudentRiskProfile(
        asset_id=asset.id,
        current_risk_level=last_record.auto_risk_level,
        is_manually_adjusted=0,
        latest_risk_score=last_record.risk_total_score,
        latest_protective_score=last_record.protective_total_score,
        latest_composite_score=last_record.composite_score,
        latest_record_id=last_record.id,
        assessment_count=num_assessments,
        last_assessed_at=last_record.created_at,
        warning_dimensions=json.dumps(warnings) if warnings else None,
    )
    db.add(rp)
    if warnings:
        print(f"  [!] 预警维度: {warnings}")
    print(f"  [+] 风险画像: 等级={last_record.auto_risk_level}, 评估次数={num_assessments}")

db.commit()
db.close()
print("\n===== 数据填充完成! =====")
print(f"共填充 {len(STUDENT_DATA)} 名学生的完整成长档案")
