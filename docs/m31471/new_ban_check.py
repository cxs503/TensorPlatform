    safe, reason = check_command_safety(command)
    if not safe:
        _audit_rejected(command, reason)
        return f"REJECTED: 命令被安全策略拦截（{reason}）"
