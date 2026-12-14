try:
    import torch_jvp_shim  # auto-apply torch 2.7.1 jvp-defect workaround in every subprocess
except Exception:
    pass
