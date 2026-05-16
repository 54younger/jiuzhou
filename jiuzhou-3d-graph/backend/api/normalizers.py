RACE_MAP = {
    "羽族": "羽族", "羽人": "羽族", "羽民": "羽族", "羽": "羽族",
    "人族": "人族", "人类": "人族", "东陆人": "人族",
    "北陆九煵部人": "蛮族", "蛮族": "蛮族", "蛮族人": "蛮族",
    "青阳部纪氏": "蛮族", "帕苏尔家族成员": "蛮族",
    "魅": "魅族", "魅族": "魅族",
    "龙族": "龙族", "河络": "河络", "鲛族": "鲛族",
    "华族": "华族",
}

SKELETON_RELATIONS = {
    "父子", "母子", "兄弟", "姐妹", "婚姻", "师徒", "师徒关系",
    "师兄弟", "君臣", "堂弟", "妹夫", "外甥", "父亲", "曾祖", "曾孙",
    "同父异母兄弟", "堂兄", "表兄", "师父", "弟子", "师兄",
}

EMOTION_RELATIONS = {
    "盟友", "敌对", "敌视", "挚友", "朋友", "恋人", "对手",
    "朋友/知己", "朋友&宿敌", "暧昧关系", "疑似暗恋", "情敌",
    "婚姻/恋爱关系", "婚姻/恋人", "效忠",
}

WEAK_RELATIONS = {
    "参与", "BEFORE", "BELONGS_TO", "会面", "结识", "国主",
}


def get_edge_category(relation: str) -> str:
    """Return 'skeleton', 'emotion', or 'weak' for a given relation string."""
    if relation in SKELETON_RELATIONS:
        return "skeleton"
    if relation in EMOTION_RELATIONS:
        return "emotion"
    return "weak"
