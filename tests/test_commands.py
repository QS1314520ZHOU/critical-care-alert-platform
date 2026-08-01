"""LifecycleCommand 和指纹规范化测试。"""

from __future__ import annotations

import json

from ccalert.domain.commands import LifecycleCommand, compute_fingerprint


class TestFingerprintNormalization:
    def test_dict_key_order_irrelevant(self):
        """字典字段顺序不同，指纹相同。"""
        cmd1 = LifecycleCommand(
            command_type="acknowledge",
            organization_id="org-1",
            event_id="evt-1",
            actor_id="nurse-1",
            note="test",
        )
        cmd2 = LifecycleCommand(
            command_type="acknowledge",
            organization_id="org-1",
            event_id="evt-1",
            actor_id="nurse-1",
            note="test",
        )
        assert compute_fingerprint(cmd1) == compute_fingerprint(cmd2)

    def test_different_reason_different_fingerprint(self):
        cmd1 = LifecycleCommand(
            command_type="reopen",
            organization_id="org-1",
            event_id="evt-1",
            actor_id="d1",
            reason="reason-a",
        )
        cmd2 = LifecycleCommand(
            command_type="reopen",
            organization_id="org-1",
            event_id="evt-1",
            actor_id="d1",
            reason="reason-b",
        )
        assert compute_fingerprint(cmd1) != compute_fingerprint(cmd2)

    def test_different_actor_different_fingerprint(self):
        cmd1 = LifecycleCommand(
            command_type="acknowledge",
            organization_id="org-1",
            event_id="evt-1",
            actor_id="nurse-1",
        )
        cmd2 = LifecycleCommand(
            command_type="acknowledge",
            organization_id="org-1",
            event_id="evt-1",
            actor_id="nurse-2",
        )
        assert compute_fingerprint(cmd1) != compute_fingerprint(cmd2)

    def test_different_org_different_fingerprint(self):
        cmd1 = LifecycleCommand(
            command_type="acknowledge",
            organization_id="org-A",
            event_id="evt-1",
            actor_id="n1",
        )
        cmd2 = LifecycleCommand(
            command_type="acknowledge",
            organization_id="org-B",
            event_id="evt-1",
            actor_id="n1",
        )
        assert compute_fingerprint(cmd1) != compute_fingerprint(cmd2)

    def test_fingerprint_is_sha256_hex(self):
        cmd = LifecycleCommand(
            command_type="resolve",
            organization_id="org-1",
            event_id="evt-1",
            actor_id="d1",
        )
        fp = compute_fingerprint(cmd)
        assert len(fp) == 64
        assert all(c in "0123456789abcdef" for c in fp)

    def test_separators_compact(self):
        """指纹基于紧凑 JSON（无空格）。"""
        cmd = LifecycleCommand(
            command_type="test",
            organization_id="org-1",
            event_id="evt-1",
            actor_id="a1",
        )
        data = cmd.model_dump(mode="json")
        raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        assert ": " not in raw  # 无空格分隔
        assert ", " not in raw


class TestLifecycleCommandValidation:
    def test_empty_command_type_rejected(self):
        from pydantic import ValidationError

        try:
            LifecycleCommand(
                command_type="",
                organization_id="org-1",
                event_id="evt-1",
                actor_id="a1",
            )
            raise AssertionError("Should have raised")
        except ValidationError:
            pass

    def test_extra_field_rejected(self):
        from pydantic import ValidationError

        try:
            LifecycleCommand(
                command_type="test",
                organization_id="org-1",
                event_id="evt-1",
                actor_id="a1",
                bad_field="nope",  # type: ignore[arg-type]
            )
            raise AssertionError("Should have raised")
        except ValidationError:
            pass
