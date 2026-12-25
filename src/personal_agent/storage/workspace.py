from pathlib import Path


class UnsafeWorkspaceError(ValueError):
    pass


class Workspace:
    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()

    def ensure_exists(self) -> None:
        self.root.mkdir(parents=True, exist_ok=False)

    def ensure_existing_or_create(self) -> None:
        if self.root.exists():
            if not self.root.is_dir():
                raise UnsafeWorkspaceError(f"Workspace path is not a directory: {self.root}")
            return
        self.root.mkdir(parents=True, exist_ok=False)

    def ensure_directory(self, relative: str) -> Path:
        base = self.root.resolve()
        target = (base / relative).resolve()
        if target == base or base not in target.parents:
            raise UnsafeWorkspaceError(f"Path escapes workspace: {relative}")
        target.mkdir(parents=True, exist_ok=True)
        if target.is_symlink():
            raise UnsafeWorkspaceError(f"Refusing symbolic-link directory: {target}")
        return target

    def safe_file(self, relative: str) -> Path:
        base = self.root.resolve()
        target = (base / relative).resolve(strict=False)
        if base not in target.parents:
            raise UnsafeWorkspaceError(f"Path escapes workspace: {relative}")
        return target
