"""Stable, non-sensitive diagnostics and result output."""
from dataclasses import asdict, dataclass
import json

@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    location: str
    message: str

class Report:
    def __init__(self):
        self.findings = []
        self.checked_files = 0
        self.checked_datasets = 0

    def add(self, severity, code, location, message):
        self.findings.append(Finding(severity, code, location, message))

    @property
    def exit_code(self):
        if any(x.severity == "fatal" for x in self.findings):
            return 2
        if any(x.severity == "error" for x in self.findings):
            return 1
        return 0

    def structured(self):
        issues = sorted(self.findings, key=lambda x: (x.location, x.code, x.severity, x.message))
        return {
            "report_version": 1,
            "status": {0: "pass", 1: "violations", 2: "error"}[self.exit_code],
            "exit_code": self.exit_code,
            "checked_datasets": self.checked_datasets,
            "checked_files": self.checked_files,
            "errors": sum(x.severity in {"error", "fatal"} for x in issues),
            "notices": sum(x.severity == "notice" for x in issues),
            "findings": [asdict(x) for x in issues],
        }

    def render(self, fmt):
        data = self.structured()
        if fmt == "json":
            return json.dumps(data, indent=2, ensure_ascii=True)
        lines = [f"DataReleaseCheck: {data['status'].upper()}",
                 f"Datasets checked: {data['checked_datasets']} | Files checked: {data['checked_files']}"]
        for x in data["findings"]:
            lines.append(f"[{x['severity'].upper()}] {x['code']} {x['location']}: {x['message']}")
        lines.append(f"Errors: {data['errors']} | Notices: {data['notices']} | Exit: {self.exit_code}")
        return "\n".join(lines)
