import subprocess


def double(value: int) -> int:
    return str(value * 2)


def list_files(directory: str):
    return subprocess.run(f"ls {directory}", shell=True, check=True)
