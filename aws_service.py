"""AWS EC2 + CloudWatch (read-only) with automatic fallback to Simulation Mode."""
import os, random, hashlib
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

load_dotenv()

try:
    import boto3
except ImportError:  # app still runs in simulation without boto3
    boto3 = None

STATE = {
    "simulation": os.getenv("SIMULATION_MODE", "true").lower() == "true",
    "last_error": None,
}
# Simulated "applied" changes: instance_id -> {"type":..., "state":...}
SIM_OVERRIDES = {}

SIM_INSTANCES = [
    {"id": "i-0a1b2c3d4e5f60001", "name": "admission-portal", "type": "t3.large", "state": "running", "az": "ap-south-1a", "bias": 78},
    {"id": "i-0a1b2c3d4e5f60002", "name": "student-erp-api", "type": "t3.xlarge", "state": "running", "az": "ap-south-1b", "bias": 18},
    {"id": "i-0a1b2c3d4e5f60003", "name": "report-batch-worker", "type": "t3.medium", "state": "running", "az": "ap-south-1a", "bias": 3},
    {"id": "i-0a1b2c3d4e5f60004", "name": "exam-results-db", "type": "t3.large", "state": "running", "az": "ap-south-1c", "bias": 50},
    {"id": "i-0a1b2c3d4e5f60005", "name": "lms-staging", "type": "t3.small", "state": "stopped", "az": "ap-south-1a", "bias": 0},
]

def _client(service):
    return boto3.client(service, region_name=os.getenv("AWS_DEFAULT_REGION", "ap-south-1"))

def _rng(seed):
    return random.Random(seed)

def _apply_override(inst):
    inst = dict(inst)
    inst.update(SIM_OVERRIDES.get(inst["id"], {}))
    return inst

def _sim_instances():
    return [_apply_override(i) for i in SIM_INSTANCES]

def get_instances():
    """Returns (instances, source). Falls back to simulation on any AWS failure."""
    if STATE["simulation"] or boto3 is None:
        if boto3 is None and not STATE["simulation"]:
            STATE["last_error"] = "boto3 is not installed."
        return _sim_instances(), "simulation"
    try:
        out = []
        for res in _client("ec2").describe_instances()["Reservations"]:
            for i in res["Instances"]:
                name = next((t["Value"] for t in i.get("Tags", []) if t["Key"] == "Name"), i["InstanceId"])
                out.append({"id": i["InstanceId"], "name": name, "type": i["InstanceType"],
                            "state": i["State"]["Name"],
                            "az": i["Placement"]["AvailabilityZone"]})
        STATE["last_error"] = None
        return out, "aws"
    except Exception as e:
        STATE["last_error"] = f"{type(e).__name__}: {e}"
        return _sim_instances(), "simulation (AWS failed)"

def _sim_metrics(inst):
    if inst["state"] != "running":
        return 0.0, 0.0
    bias = next((i["bias"] for i in SIM_INSTANCES if i["id"] == inst["id"]), 40)
    # Applied simulated changes shift the load: smaller box -> higher %.
    orig = next((i["type"] for i in SIM_INSTANCES if i["id"] == inst["id"]), inst["type"])
    from cost_calculator import ORDER
    if orig in ORDER and inst["type"] in ORDER:
        bias = min(97, max(1, bias * (1.6 ** (ORDER.index(orig) - ORDER.index(inst["type"])))))
    r = random.Random()
    cpu = min(100, max(0, bias + r.uniform(-6, 6)))
    mem = min(100, max(5, bias * 0.8 + 15 + r.uniform(-5, 5)))
    return round(cpu, 1), round(mem, 1)

def get_current_metrics(inst, source):
    """Latest CPU and memory %. Memory needs the CloudWatch Agent; otherwise it is estimated."""
    if source != "aws":
        return (*_sim_metrics(inst), "simulation")
    if inst["state"] != "running":
        return 0.0, 0.0, "aws"
    try:
        cw = _client("cloudwatch")
        end = datetime.now(timezone.utc)
        start = end - timedelta(minutes=30)

        def q(ns, metric):
            r = cw.get_metric_statistics(
                Namespace=ns, MetricName=metric,
                Dimensions=[{"Name": "InstanceId", "Value": inst["id"]}],
                StartTime=start, EndTime=end, Period=300, Statistics=["Average"])
            pts = sorted(r["Datapoints"], key=lambda p: p["Timestamp"])
            return round(pts[-1]["Average"], 1) if pts else None

        cpu = q("AWS/EC2", "CPUUtilization")
        mem = q("CWAgent", "mem_used_percent")
        if cpu is None:
            cpu = 0.0
        if mem is None:  # CloudWatch Agent not installed -> deterministic estimate
            mem = round(min(95, cpu * 0.7 + 20 + _rng(inst["id"]).uniform(0, 8)), 1)
        return cpu, mem, "aws"
    except Exception as e:
        STATE["last_error"] = f"{type(e).__name__}: {e}"
        return (*_sim_metrics(inst), "simulation (AWS failed)")

def get_cpu_series(inst, source, points=12):
    """CPU trend (last hour) for charts."""
    labels, vals = [], []
    if source == "aws" and inst["state"] == "running":
        try:
            end = datetime.now(timezone.utc)
            r = _client("cloudwatch").get_metric_statistics(
                Namespace="AWS/EC2", MetricName="CPUUtilization",
                Dimensions=[{"Name": "InstanceId", "Value": inst["id"]}],
                StartTime=end - timedelta(hours=1), EndTime=end, Period=300, Statistics=["Average"])
            for p in sorted(r["Datapoints"], key=lambda p: p["Timestamp"]):
                labels.append(p["Timestamp"].astimezone().strftime("%H:%M"))
                vals.append(round(p["Average"], 1))
            return labels, vals
        except Exception as e:
            STATE["last_error"] = f"{type(e).__name__}: {e}"
    now = datetime.now()
    cpu, _ = _sim_metrics(inst)
    r = random.Random()
    for k in range(points, 0, -1):
        labels.append((now - timedelta(minutes=5 * k)).strftime("%H:%M"))
        vals.append(0.0 if inst["state"] != "running" else round(min(100, max(0, cpu + r.uniform(-8, 8))), 1))
    return labels, vals
