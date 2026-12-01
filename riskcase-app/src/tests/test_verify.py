# src/tests/test_verify.py
from src.lib.verify import verify_quote, check_numbers

def test_verify_quote_rejects_one_char_diff():
    src = ["任一交易日持有的最高合约价值不超过人民币15亿元"]
    assert verify_quote("任一交易日持有的最高合约价值不超过人民币16亿元", src) is False

def test_verify_quote_normalizes_punctuation():
    src = ["额度：不超过15亿元；场所限于境内"]
    assert verify_quote("额度:不超过15亿元;场所限于境内", src) is True

def test_check_numbers_flags_fabricated():
    allowed = {"15", "0.4%", "118"}
    flagged = check_numbers("覆盖率约0.4%，额度15亿元，年营收118亿，另外浮亏2.38亿元", allowed)
    assert "2.38" in flagged and "0.4" not in flagged and "15" not in flagged

def test_verify_quote_empty_is_false():
    # 控制器裁定 2：归一化后为空串的引文不算命中（fail-closed，不因空串 in 任意串而放行）
    assert verify_quote("。；：", ["任一交易日持有的最高合约价值不超过人民币15亿元"]) is False
