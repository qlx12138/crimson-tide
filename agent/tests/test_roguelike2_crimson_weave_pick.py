"""厄愿潮声战前选角：先选「雷之邀约」，三卡页循环刷新只认「露西亚·深红囚影」。

规则（2027-01 确认）：
- 邀约选择页 5 张「X之邀约」，LV2 稀有卡固定在最左、元素每局随机，其余 4 张 LV1；
  要选「雷之邀约」（雷属性池才有机会出深红囚影），雷卡可能在 1 位(雷是 LV2)、4 位或 5 位，
  所以按整行 OCR 认字、不依赖卡位。第 5 张卡会超出屏幕右缘被截断（名字只剩「雷之邀」），
  因此 OCR 只认前缀「雷之邀」，认完整「雷之邀约」会在第 5 位时卡死。
- 三卡页（标题「X之邀约LVx」）只认目标角色深红囚影，没出目标时先刷新（要有次数才刷），
  刷新次数为 0 走「刷新次数为0_厄愿潮声」的退出重开链，**不设重开上限**。
"""

from __future__ import annotations

from test_support.r2_pipeline import locale_r2_nodes, r2_nodes

from action.basics import roguelike2_roster as roster

TARGET = "深红囚影"
TARGET_NAMES = [TARGET, *roster.ALIASES[TARGET]]
PERSON_NODES = tuple(f"选择人物{index}_厄愿潮声" for index in (1, 2, 3))
SLOT_ROIS = ([242, 440, 145, 24], [577, 440, 145, 24], [903, 440, 145, 24])
INVITE_NODES = ("邀约选择_厄愿潮声", "邀约选择二次点击_厄愿潮声")
INVITE_ROI = [70, 360, 1210, 38]
INVITE_TEXT = "雷之邀"
OLD_WIDE_NAMES = ("誓焰", "超刻", "深谣", "终焉", "深痕", "启明", "森息")


def _nodes() -> dict:
    return r2_nodes()


def test_roster_aliases_cover_target_only():
    """目标名单 = 深红囚影 + OCR 实测残读，不含其他角色。"""
    assert TARGET_NAMES == ["深红囚影", "囚影", "红网", "深红内"]
    assert set(TARGET_NAMES).isdisjoint(OLD_WIDE_NAMES)
    assert roster.element_of_role(TARGET) == "雷"


def test_invite_pick_is_thunder_invitation():
    """邀约选择：整行 OCR 找前缀「雷之邀」（兼容被右缘截断的第 5 张卡），不认 LV2。"""
    for name in INVITE_NODES:
        rec = _nodes()[name]["recognition"]
        assert rec["type"] == "OCR", name
        assert rec["param"]["roi"] == INVITE_ROI, name
        assert rec["param"]["expected"] == INVITE_TEXT, name
        # 雷卡可能在第 1(雷是 LV2)、第 4 或第 5 位：ROI 必须横跨整排 5 张卡
        x, y, w, h = INVITE_ROI
        assert x <= 84 and x + w >= 1272, name
        assert y <= 370 and y + h >= 388, name
        assert _nodes()[name]["action"] == {"type": "Click"}, name


def test_invite_nodes_no_longer_hardcode_lv2():
    nodes = _nodes()
    for name in (*INVITE_NODES, "确认选中邀约", "邀约点击失败_厄愿潮声"):
        raw = str(nodes[name])
        assert "之邀约LV2" not in raw, name
        assert "之邀约LV\\d" not in raw, name


def test_confirm_invite_clicks_next_step_without_slot_bound_color_check():
    """确认选中：只认「雷之邀约卡还在屏上（前缀命中）+ 下一步」，点下一步进三卡页。

    旧版夹了一个按最左 LV2 卡标定的选中高亮色检（roi_offset 相对 OCR 框），雷卡会在第 1 或
    第 4 位，按卡位色检会把第 4 位卡死，所以这里改成不依赖卡位。
    """
    nodes = _nodes()
    confirm = nodes["确认选中邀约"]
    assert confirm["recognition"]["type"] == "And"
    assert confirm["recognition"]["param"]["all_of"] == ["邀约选择_厄愿潮声", "下一步"]
    assert confirm["recognition"]["param"]["box_index"] == 1  # 点「下一步」的框
    assert confirm["action"] == {"type": "Click"}
    assert confirm["next"] == ["选择角色_厄愿潮声"]
    assert "ColorMatch" not in str(confirm)
    # 点完没进三卡页时，重试节点也认同一张雷卡（不是旧的火之邀约LV2）
    retry = nodes["邀约点击失败_厄愿潮声"]
    assert retry["recognition"]["param"]["all_of"] == ["邀约选择_厄愿潮声"]


def test_three_cards_only_pick_target_role():
    """三张角色卡只认深红囚影（含残读），各格 ROI 与「点名字上方招募」偏移不变。"""
    nodes = _nodes()
    for index, name in enumerate(PERSON_NODES):
        rec = nodes[name]["recognition"]
        assert rec["type"] == "OCR", name
        assert rec["param"]["roi"] == SLOT_ROIS[index], name
        assert rec["param"]["only_rec"] is True, name
        assert rec["param"]["expected"] == TARGET_NAMES, name
        assert nodes[name]["action"] == {
            "type": "Click",
            "param": {"target_offset": [40, -60, -90, 0]},
        }, name
        assert nodes[name]["next"] == ["招募人物_厄愿潮声", name], name


def test_refresh_is_gated_by_count_and_waits_for_flip():
    """刷新找目标：必须同时看到「刷新 N（N≥1）」和「刷新」才点；点完等翻牌停。"""
    nodes = _nodes()
    refresh = nodes["刷新找目标_厄愿潮声"]
    assert refresh.get("enabled", True) is True
    assert refresh["recognition"]["type"] == "And"
    assert refresh["recognition"]["param"]["all_of"] == [
        "刷新次数大于0_厄愿潮声",
        "刷新人物_厄愿潮声",
    ]
    assert refresh["recognition"]["param"]["box_index"] == 1
    assert refresh["action"] == {"type": "Click"}
    assert refresh["post_wait_freezes"]["time"] > 0
    # 不设上限：重开/刷新都不限次数
    assert "max_hit" not in refresh
    assert "max_hit" not in nodes["刷新次数为0_厄愿潮声"]


def test_char_select_next_order_prefers_target_then_refresh():
    """三卡页决策顺序：目标卡 → 招募次数0 → 刷新0(退出重开) → 刷新找目标 → 其余兜底。"""
    nodes = _nodes()
    nxt = [str(x) for x in nodes["选择角色_厄愿潮声"]["next"]]
    bare = [item.removeprefix("[JumpBack]") for item in nxt]
    assert bare == [
        "选择人物1_厄愿潮声",
        "选择人物2_厄愿潮声",
        "选择人物3_厄愿潮声",
        "招募次数0_厄愿潮声",
        "刷新次数为0_厄愿潮声",
        "邀约选择二次点击_厄愿潮声",
        "刷新找目标_厄愿潮声",
        "下一步",
        "意外点击_羁绊选择",
        "取消_厄愿潮声",
    ]
    # 刷新必须是 JumpBack：刷完回三卡页重看，而不是从刷新节点往下走
    assert "[JumpBack]刷新找目标_厄愿潮声" in nxt
    # 旧的无门控刷新节点不能被三卡页直接引用（局内「刷新找同属性」还在用它）
    assert "[JumpBack]刷新人物_厄愿潮声" not in nxt


def test_refresh_exhausted_keeps_retry_chain():
    """刷新次数为 0 仍走原来的退出重开链：不设上限，重开后再选雷之邀约。"""
    node = _nodes()["刷新次数为0_厄愿潮声"]
    nxt = [str(x).removeprefix("[JumpBack]") for x in node["next"]]
    assert "返回" in nxt and "确定" in nxt
    assert "厄愿潮声主界面" in nxt
    assert "max_hit" not in node
    assert node["focus"]["Node.Recognition.Succeeded"] == "$focus.刷新次数为0_厄愿潮声"


def test_locale_overrides_use_v2_shape_and_target_names():
    """繁中/日文覆写：v2 字段形状（平铺 expected 会被忽略），且只含雷之邀约前缀 + 深红囚影。"""
    for locale, invite_expected in (
        ("zh_TW", {"雷之邀"}),
        ("ja_JP", {"雷の招", "雷之邀"}),
    ):
        nodes = locale_r2_nodes(locale)
        for name in INVITE_NODES:
            rec = nodes[name]["recognition"]["param"]
            assert "expected" not in nodes[name], (locale, name)
            assert set(rec["expected"]) == invite_expected, (locale, name)
        for name in PERSON_NODES:
            rec = nodes[name]["recognition"]["param"]
            assert "expected" not in nodes[name], (locale, name)
            names = set(rec["expected"])
            assert TARGET in names, (locale, name)
            assert names.isdisjoint(OLD_WIDE_NAMES), (locale, name)
