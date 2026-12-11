"""Rule-based autoscaling recommendations. Never changes real AWS resources."""
import cost_calculator as cc

CPU_HIGH, CPU_LOW, CPU_IDLE = 75, 30, 5
MEM_HIGH = 85

def recommend(inst, cpu, mem):
    t, state = inst["type"], inst["state"]
    base = {"instance_id": inst["id"], "name": inst["name"], "current_type": t,
            "cpu": cpu, "memory": mem}
    if state != "running":
        return {**base, "action": "NO_ACTION", "target_type": t, "monthly_savings": 0,
                "reason": "Instance is not running, so it has no compute cost."}
    if cpu < CPU_IDLE:
        return {**base, "action": "STOP", "target_type": t, "monthly_savings": cc.monthly(t),
                "reason": f"CPU averages {cpu}% (< {CPU_IDLE}%). Instance looks idle; stop it."}
    if cpu < CPU_LOW and mem < 60:
        n = cc.smaller(t)
        if n != t:
            return {**base, "action": "SCALE_DOWN", "target_type": n,
                    "monthly_savings": cc.savings(t, n),
                    "reason": f"CPU {cpu}% and memory {mem}% are low; downsize to {n}."}
    if cpu > CPU_HIGH or mem > MEM_HIGH:
        n = cc.larger(t)
        if n != t:
            return {**base, "action": "SCALE_UP", "target_type": n,
                    "monthly_savings": cc.savings(t, n),
                    "reason": f"High load (CPU {cpu}%, memory {mem}%); upsize to {n}."}
    return {**base, "action": "NO_ACTION", "target_type": t, "monthly_savings": 0,
            "reason": "Utilisation is within the healthy range."}
