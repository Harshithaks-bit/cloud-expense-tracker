from flask import Flask, jsonify, render_template, request
import aws_service as aws
import database as db
import cost_calculator as cc
from autoscaling import recommend

app = Flask(__name__)
db.init_db()

def snapshot(save=False):
    """Instances with current metrics and the data source used."""
    instances, source = aws.get_instances()
    rows = []
    for i in instances:
        cpu, mem, src = aws.get_current_metrics(i, source)
        rows.append({**i, "cpu": cpu, "memory": mem, "monthly_cost": cc.monthly(i["type"], i["state"])})
        if save and i["state"] == "running":
            db.save_monitoring(i["id"], cpu, mem, src)
    return rows, source

@app.route("/")
def monitoring_page():
    return render_template("monitoring.html")

@app.route("/optimization")
def optimization_page():
    return render_template("optimization.html")

@app.route("/api/mode", methods=["GET", "POST"])
def mode():
    if request.method == "POST":
        aws.STATE["simulation"] = bool(request.get_json(force=True).get("simulation", True))
        aws.STATE["last_error"] = None
    return jsonify(simulation=aws.STATE["simulation"], error=aws.STATE["last_error"])

@app.route("/api/monitoring")
def api_monitoring():
    rows, source = snapshot(save=True)
    running = [r for r in rows if r["state"] == "running"]
    avg = lambda k: round(sum(r[k] for r in running) / len(running), 1) if running else 0
    return jsonify(instances=rows, source=source, error=aws.STATE["last_error"],
                   summary={"total": len(rows), "running": len(running),
                            "avg_cpu": avg("cpu"), "avg_memory": avg("memory")})

@app.route("/api/cpu-trend/<instance_id>")
def api_trend(instance_id):
    instances, source = aws.get_instances()
    inst = next((i for i in instances if i["id"] == instance_id), None)
    if not inst:
        return jsonify(error="Instance not found"), 404
    labels, values = aws.get_cpu_series(inst, source)
    return jsonify(labels=labels, values=values)

@app.route("/api/history")
def api_history():
    return jsonify(db.get_monitoring())

@app.route("/api/optimization")
def api_optimization():
    rows, source = snapshot()
    recs = [recommend(r, r["cpu"], r["memory"]) for r in rows]
    current = sum(r["monthly_cost"] for r in rows)
    potential = sum(x["monthly_savings"] for x in recs)
    return jsonify(recommendations=recs, source=source, error=aws.STATE["last_error"],
                   instances=rows,
                   cost={"current_monthly": round(current, 2),
                         "potential_savings": round(potential, 2),
                         "optimised_monthly": round(current - potential, 2),
                         "annual_savings": round(potential * 12, 2)})

@app.route("/api/simulate", methods=["POST"])
def api_simulate():
    """Applies a recommendation to the SIMULATED fleet only. Real AWS is never modified."""
    data = request.get_json(force=True)
    if not aws.STATE["simulation"]:
        return jsonify(error="Simulation controls are only available in Simulation Mode. "
                             "The dashboard never changes real AWS resources."), 400
    iid, action = data.get("instance_id"), data.get("action")
    inst = next((i for i in aws.get_instances()[0] if i["id"] == iid), None)
    if not inst:
        return jsonify(error="Instance not found"), 404
    old, new, saved = inst["type"], inst["type"], 0.0
    if action == "STOP":
        saved = cc.monthly(old)
        aws.SIM_OVERRIDES.setdefault(iid, {})["state"] = "stopped"
    elif action in ("SCALE_DOWN", "SCALE_UP"):
        new = cc.smaller(old) if action == "SCALE_DOWN" else cc.larger(old)
        saved = cc.savings(old, new)
        aws.SIM_OVERRIDES.setdefault(iid, {})["type"] = new
    else:
        return jsonify(error="Unsupported action"), 400
    db.save_optimization(iid, action, old, new, saved, "simulation")
    return jsonify(ok=True, message=f"{action} applied to {inst['name']}: {old} -> {new}. Monthly change: ${saved}")

@app.route("/api/simulate/reset", methods=["POST"])
def api_reset():
    aws.SIM_OVERRIDES.clear()
    db.clear_optimizations()
    return jsonify(ok=True)

@app.route("/api/optimization-history")
def api_opt_history():
    return jsonify(db.get_optimizations())

if __name__ == "__main__":
    app.run(debug=True, port=5000)
