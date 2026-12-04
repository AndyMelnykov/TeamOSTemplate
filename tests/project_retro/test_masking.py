from masking import REDACTED, mask_secrets


def test_mask_secrets():
    s = "key sk-ant-api03-abcdefghijklmnop1234 and ghp_abcdefghijklmnopqrstu1234 password=hunter2 Bearer abc.def"
    out = mask_secrets(s)
    for secret in ["sk-ant-api03-abcdefghijklmnop1234", "ghp_abcdefghijklmnopqrstu1234", "hunter2", "abc.def"]:
        assert secret not in out
    assert out.count(REDACTED) == 4


def test_mask_secrets_keeps_key_name_and_other_vendors():
    out = mask_secrets("api_key: abc123 xoxb-1234567890-abc AKIAABCDEFGHIJKLMNOP SECRET=zzz")
    assert out.startswith("api_key: [REDACTED]") and "SECRET=[REDACTED]" in out
    for secret in ["abc123", "xoxb-1234567890-abc", "AKIAABCDEFGHIJKLMNOP", "zzz"]:
        assert secret not in out


def test_mask_secrets_leaves_ordinary_text_alone():
    text = "the token budget and a secret garden; ask-ant and task-description-handler-name are fine"
    assert mask_secrets(text) == text
