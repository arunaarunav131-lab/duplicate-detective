from dataclasses import asdict, dataclass, field


@dataclass
class Endpoint:
    """One HTTP endpoint, whatever language or spec it came from."""

    repo: str
    method: str
    path: str
    handler: str = ""
    summary: str = ""
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    file: str = ""
    line: int = 0

    @property
    def id(self) -> str:
        return f"{self.repo} {self.method} {self.path}"

    def to_dict(self) -> dict:
        return {"id": self.id, **asdict(self)}
