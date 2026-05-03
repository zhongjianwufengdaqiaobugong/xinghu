# 预设评估维度和题目
# 基于 Bronfenbrenner 生态系统理论 + SDQ 简化版
# is_core: 1=核心必做题(24题), 0=扩展题(30题)
# 核心题选取依据: 每维度2题, 心理测量学最低信度要求

import json

RISK_SCORE_LABELS = json.dumps({"1": "从不", "2": "偶尔", "3": "有时", "4": "经常", "5": "总是"}, ensure_ascii=False)
RESILIENCE_SCORE_LABELS = json.dumps({"1": "完全没有", "2": "很少", "3": "一般", "4": "较多", "5": "充分"}, ensure_ascii=False)

# (code, name, category, weight, description, items)
# items: list of (question, source, is_core) tuples
# source: "observer" = 评估人观察/问监护人, "interactive" = 孩子互动问答
# is_core: 1 = 核心必做题, 0 = 扩展题
DEFAULT_DIMENSIONS = [
    # ===== 风险因素 =====
    ("family_env", "家庭环境", "risk", 1.2, "评估家庭生活环境中的不利因素", [
        ("家庭成员之间经常发生冲突或争吵", "observer", 1),
        ("家庭中存在长期患病或残疾的成员需要照护", "observer", 0),
        ("监护人因工作等原因长期不在身边（留守情况）", "observer", 1),
        ("家庭居住条件拥挤或设施不完善", "observer", 0),
        ("家庭缺乏稳定的日常生活规律（作息/饮食不规律）", "observer", 0),
        ("家庭中存在物质滥用（酗酒等）或不良行为", "observer", 0),
    ]),
    ("academic", "学业困难", "risk", 1.0, "评估学业方面的困难和障碍", [
        ("学习成绩明显低于同龄人平均水平", "observer", 0),
        ("对学习缺乏兴趣或主动性", "observer", 1),
        ("经常出现作业无法完成或质量很差的情况", "observer", 0),
        ("存在注意力不集中或学习障碍的迹象", "observer", 0),
        ("因学习困难产生厌学或逃学倾向", "observer", 1),
    ]),
    ("behavior", "行为问题", "risk", 1.1, "评估行为方面的异常表现", [
        ("存在攻击性行为（打人、骂人、破坏物品）", "observer", 1),
        ("经常违反学校或家庭规则", "observer", 0),
        ("存在说谎、偷窃等不诚实行为", "observer", 0),
        ("出现自我伤害或危险行为", "observer", 1),
        ("对权威人物（老师、家长）表现出持续对抗", "observer", 0),
    ]),
    ("mental_health", "心理健康", "risk", 1.3, "评估心理和情绪健康状态", [
        ("经常表现出悲伤、焦虑或情绪低落", "interactive", 1),
        ("社交退缩，不愿与他人交流", "interactive", 0),
        ("睡眠障碍（入睡困难、噩梦、早醒）", "observer", 0),
        ("食欲明显变化（暴饮暴食或厌食）", "observer", 0),
        ("表达过对生活缺乏希望或意义感", "interactive", 1),
    ]),
    ("peer", "同伴关系", "risk", 0.9, "评估同伴交往中的不良状况", [
        ("在同龄人中经常被排斥或欺负", "interactive", 1),
        ("缺少同龄朋友或社交圈子极小", "interactive", 1),
        ("与行为不良的同伴交往密切", "observer", 0),
        ("在社交场合中表现出明显的不适或困难", "interactive", 0),
    ]),
    ("economic", "经济状况", "risk", 1.0, "评估家庭经济方面的困难", [
        ("家庭收入不稳定或低于基本生活保障线", "observer", 1),
        ("因经济原因无法满足学习用品或基本需求", "observer", 1),
        ("家庭负债严重影响日常生活", "observer", 0),
        ("监护人因经济压力无暇照顾孩子", "observer", 0),
    ]),
    # ===== 韧性因素 =====
    ("social_support", "社会支持", "protective", 1.1, "评估来自社会各方面的支持力度", [
        ("身边有可以信任和倾诉的成年人", "interactive", 1),
        ("社区或学校提供了课后辅导或兴趣活动", "observer", 1),
        ("有稳定的邻里关系和社区归属感", "interactive", 0),
        ("能够在需要时获得来自社会组织的帮助", "observer", 0),
        ("所在学校对困难学生有关注和帮扶机制", "observer", 0),
    ]),
    ("self_efficacy", "自我效能", "protective", 1.0, "评估儿童的自我认知和信心", [
        ("面对困难时相信自己能够克服", "interactive", 1),
        ("有明确的个人兴趣爱好或特长", "interactive", 1),
        ("能够设定目标并为之努力", "interactive", 0),
        ("从过去的成功经历中获得自信", "interactive", 0),
    ]),
    ("parent_child", "亲子关系", "protective", 1.2, "评估监护人与儿童的互动质量", [
        ("监护人能够倾听并理解孩子的想法", "interactive", 1),
        ("家庭中有定期的亲子互动时间", "observer", 0),
        ("监护人对孩子的学习和成长表现出关心", "observer", 0),
        ("孩子遇到问题时愿意主动向监护人求助", "interactive", 1),
        ("监护人对孩子有合理的期望和鼓励", "observer", 0),
    ]),
    ("school_adapt", "学校适应", "protective", 1.0, "评估在学校环境中的适应能力", [
        ("与至少一位老师关系良好", "interactive", 1),
        ("能够积极参与课堂活动", "observer", 0),
        ("在学校有归属感和安全感", "interactive", 1),
        ("学校成绩有稳定或上升的趋势", "observer", 0),
    ]),
    ("emotion_reg", "情绪调节", "protective", 1.0, "评估情绪管理和调节能力", [
        ("能够用语言表达自己的情绪", "interactive", 1),
        ("生气或难过时有健康的应对方式", "interactive", 1),
        ("能够在情绪激动后较快恢复平静", "interactive", 0),
        ("能够理解和体谅他人的感受", "interactive", 0),
    ]),
    ("community", "社区资源", "protective", 0.8, "评估所在社区可利用的资源", [
        ("住所附近有安全的活动场所（公园、图书馆等）", "observer", 1),
        ("能够接触到心理咨询或社工服务资源", "observer", 1),
        ("社区中有志愿者或公益组织定期关注", "observer", 0),
    ]),
]

# 核心题的维度代码+sort_order映射，用于迁移已有数据
CORE_ITEM_MAP = {}
for _code, _name, _cat, _w, _desc, _items in DEFAULT_DIMENSIONS:
    for _idx, _item_tuple in enumerate(_items):
        if _item_tuple[2] == 1:
            CORE_ITEM_MAP.setdefault(_code, []).append(_idx)


def init_assessment_presets(tenant_db):
    """为租户数据库初始化预设评估维度和题目。
    检查是否已存在以避免重复插入。
    """
    from app.models.tenant import AssessmentDimension, AssessmentItem

    existing = tenant_db.query(AssessmentDimension).first()
    if existing:
        return  # 已初始化过

    dim_order = 0
    for code, name, category, weight, desc, items in DEFAULT_DIMENSIONS:
        score_labels = RISK_SCORE_LABELS if category == "risk" else RESILIENCE_SCORE_LABELS
        dim = AssessmentDimension(
            name=name, code=code, category=category,
            weight=weight, description=desc,
            is_predefined=1, sort_order=dim_order, status=1
        )
        tenant_db.add(dim)
        tenant_db.flush()  # 获取 dim.id

        for idx, item_tuple in enumerate(items):
            question, source = item_tuple[0], item_tuple[1]
            is_core = item_tuple[2] if len(item_tuple) > 2 else 0
            item = AssessmentItem(
                dimension_id=dim.id, question=question, source=source,
                score_min=1, score_max=5, score_labels=score_labels,
                is_reverse=0, is_core=is_core,
                is_predefined=1, sort_order=idx, status=1
            )
            tenant_db.add(item)

        dim_order += 1

    tenant_db.commit()
